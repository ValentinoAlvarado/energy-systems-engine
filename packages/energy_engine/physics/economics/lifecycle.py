from __future__ import annotations

import math
from datetime import date
from typing import Any


class LifecycleEconomicsError(ValueError):
    """Invalid cash flow, energy forecast or procurement quote input."""


def _finite(name: str, value: Any) -> float:
    if isinstance(value, bool):
        raise LifecycleEconomicsError(f"{name} must be finite")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise LifecycleEconomicsError(f"{name} must be finite") from exc
    if not math.isfinite(number):
        raise LifecycleEconomicsError(f"{name} must be finite")
    return number


def _nonnegative(name: str, value: Any) -> float:
    number = _finite(name, value)
    if number < 0:
        raise LifecycleEconomicsError(f"{name} cannot be negative")
    return number


def _positive(name: str, value: Any) -> float:
    number = _finite(name, value)
    if number <= 0:
        raise LifecycleEconomicsError(f"{name} must be greater than zero")
    return number


def lifecycle_cost_analysis(
    *,
    initial_capex_pen: float,
    annual_opex_pen: list[float],
    annual_maintenance_pen: list[float],
    annual_energy_delivered_kwh: list[float],
    discount_rate_pct: float,
    replacement_events: list[dict[str, float]],
    residual_value_pen: float = 0.0,
    cashflow_basis: str,
    currency: str = "PEN",
    scenario_id: str,
    evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Calculate NPC/TCO and discounted delivered-energy LCOE from explicit series.

    Every annual series must have the same horizon. Replacement events are
    explicit cash flows. The discount rate and cash flows must both be real or
    both nominal; inflation/escalation is never silently introduced.
    """
    capex = _nonnegative("initial_capex_pen", initial_capex_pen)
    residual = _nonnegative("residual_value_pen", residual_value_pen)
    rate_pct = _finite("discount_rate_pct", discount_rate_pct)
    if rate_pct <= -100.0:
        raise LifecycleEconomicsError("discount_rate_pct must be greater than -100 percent")
    rate = rate_pct / 100.0
    basis = str(cashflow_basis or "").strip().upper()
    if basis not in {"REAL", "NOMINAL"}:
        raise LifecycleEconomicsError("cashflow_basis must be REAL or NOMINAL")
    if currency != "PEN":
        raise LifecycleEconomicsError("This project calculation requires PEN cash flows; convert foreign quotes using a sourced FX rate before calculation")
    if not scenario_id.strip():
        raise LifecycleEconomicsError("scenario_id cannot be empty")
    if not annual_opex_pen or not annual_maintenance_pen or not annual_energy_delivered_kwh:
        raise LifecycleEconomicsError("Annual operating, maintenance and energy series must be supplied")
    horizon = len(annual_energy_delivered_kwh)
    if len(annual_opex_pen) != horizon or len(annual_maintenance_pen) != horizon:
        raise LifecycleEconomicsError("OPEX, maintenance and energy series must have the same horizon")
    if horizon < 1:
        raise LifecycleEconomicsError("Analysis horizon must contain at least one year")
    opex = [_nonnegative(f"annual_opex_pen[{i}]", x) for i, x in enumerate(annual_opex_pen)]
    maintenance = [_nonnegative(f"annual_maintenance_pen[{i}]", x) for i, x in enumerate(annual_maintenance_pen)]
    energy = [_nonnegative(f"annual_energy_delivered_kwh[{i}]", x) for i, x in enumerate(annual_energy_delivered_kwh)]
    if not any(item > 0 for item in energy):
        raise LifecycleEconomicsError("At least one year must deliver positive energy for LCOE")
    replacements_by_year: dict[int, float] = {}
    for index, event in enumerate(replacement_events or []):
        year_number = _finite(f"replacement_events[{index}].year", event.get("year"))
        cost = _nonnegative(f"replacement_events[{index}].cost_pen", event.get("cost_pen"))
        if not year_number.is_integer() or not 1 <= int(year_number) <= horizon:
            raise LifecycleEconomicsError("Replacement year must be an integer within the analysis horizon")
        replacements_by_year[int(year_number)] = replacements_by_year.get(int(year_number), 0.0) + cost
    discounted_costs = []
    discounted_energy = []
    for year_number in range(1, horizon + 1):
        factor = (1.0 + rate) ** year_number
        annual_cost = opex[year_number - 1] + maintenance[year_number - 1] + replacements_by_year.get(year_number, 0.0)
        discounted_costs.append({
            "year": year_number,
            "opex_pen": opex[year_number - 1],
            "maintenance_pen": maintenance[year_number - 1],
            "replacement_pen": replacements_by_year.get(year_number, 0.0),
            "discount_factor": 1.0 / factor,
            "discounted_cost_pen": annual_cost / factor,
            "energy_delivered_kwh": energy[year_number - 1],
            "discounted_energy_kwh": energy[year_number - 1] / factor,
        })
        discounted_energy.append(energy[year_number - 1] / factor)
    discounted_residual = residual / ((1.0 + rate) ** horizon)
    npc = capex + sum(item["discounted_cost_pen"] for item in discounted_costs) - discounted_residual
    energy_denominator = sum(discounted_energy)
    lcoe = npc / energy_denominator
    record = evidence if isinstance(evidence, dict) else {}
    required = (
        "capex_source", "opex_basis", "maintenance_basis", "annual_energy_calculation_source",
        "currency_fx_basis", "cashflow_basis", "base_year", "energy_boundary",
        "price_basis", "reviewed_by_finance_or_engineering", "reviewer_id", "review_date",
    )
    missing = [key for key in required if record.get(key) in (None, "")]
    if record.get("reviewed_by_finance_or_engineering") is not True:
        missing.append("reviewed_by_finance_or_engineering")
    if str(record.get("cashflow_basis") or "").strip().upper() != basis:
        missing.append("cashflow_basis_consistent_with_calculation")
    return {
        "calculation_status": "PASS",
        "release_status": "PASS" if not missing else "HOLD",
        "scenario_id": scenario_id,
        "currency": currency,
        "cashflow_basis": basis,
        "analysis_horizon_years": horizon,
        "discount_rate_pct": rate_pct,
        "initial_capex_pen": capex,
        "replacement_events": replacements_by_year,
        "discounted_residual_value_pen": discounted_residual,
        "net_present_cost_pen": npc,
        "total_cost_of_ownership_pen": npc,
        "discounted_energy_delivered_kwh": energy_denominator,
        "lcoe_pen_per_kwh": lcoe,
        "annual_detail": discounted_costs,
        "missing_evidence": missing,
        "economic_boundary": "System boundary is the delivered AC energy at the declared load bus. It excludes external costs not included in the supplied cash flows.",
    }


def validate_bom_quote(
    *,
    manufacturer: str,
    mpn: str,
    supplier: str,
    quantity: float,
    unit_price: float,
    currency: str,
    quote_date: str,
    valid_until: str | None,
    delivery_country: str,
    stock_status: str,
    lead_time_days: int | None,
    as_of_date: str,
    offer_reference: str,
    source_url: str,
    incoterm: str,
    incoterm_location: str,
    freight_included: bool,
    freight_cost_pen: float | None,
    taxes_included: bool,
    import_taxes_pen: float | None,
    warranty_months: int,
    fx_to_pen: float | None = None,
    fx_source: str | None = None,
    fx_date: str | None = None,
    evidence_reviewed: bool = False,
) -> dict[str, Any]:
    """Audit quote identity, validity, Incoterm, landed cost and Peru delivery.

    Foreign freight and tax amounts are explicitly entered in PEN. The unit
    price alone is converted from the quoted currency. No tariff, tax, freight,
    FX or stock-status assumptions are embedded.
    """
    for key, value in (
        ("manufacturer", manufacturer), ("mpn", mpn), ("supplier", supplier),
        ("delivery_country", delivery_country), ("offer_reference", offer_reference),
        ("source_url", source_url), ("incoterm_location", incoterm_location),
    ):
        if not str(value or "").strip():
            raise LifecycleEconomicsError(f"{key} is required")

    qty = _positive("quantity", quantity)
    price = _nonnegative("unit_price", unit_price)
    ccy = str(currency or "").strip().upper()
    if ccy not in {"PEN", "USD", "EUR"}:
        raise LifecycleEconomicsError("currency must be PEN, USD or EUR")

    term = str(incoterm or "").strip().upper()
    supported_incoterms = {"EXW", "FCA", "CPT", "CIP", "DAP", "DPU", "DDP", "FAS", "FOB", "CFR", "CIF"}
    if term not in supported_incoterms:
        raise LifecycleEconomicsError("incoterm must be a recognised Incoterms rule (2020 set)")
    if not isinstance(freight_included, bool) or not isinstance(taxes_included, bool):
        raise LifecycleEconomicsError("freight_included and taxes_included must be explicit booleans")
    if freight_included:
        freight_pen = 0.0
        if freight_cost_pen not in (None, 0, 0.0):
            raise LifecycleEconomicsError("Do not add freight_cost_pen when freight_included is true")
    else:
        freight_pen = _nonnegative("freight_cost_pen", freight_cost_pen)

    if taxes_included:
        taxes_pen = 0.0
        if import_taxes_pen not in (None, 0, 0.0):
            raise LifecycleEconomicsError("Do not add import_taxes_pen when taxes_included is true")
    else:
        taxes_pen = _nonnegative("import_taxes_pen", import_taxes_pen)

    if not valid_until:
        raise LifecycleEconomicsError("valid_until is required; open-ended quotation cannot be released")
    try:
        qdate = date.fromisoformat(quote_date)
        asof = date.fromisoformat(as_of_date)
        valid = date.fromisoformat(valid_until)
    except (TypeError, ValueError) as exc:
        raise LifecycleEconomicsError("quote_date, valid_until and as_of_date must be ISO dates") from exc
    if qdate > asof:
        raise LifecycleEconomicsError("quote_date cannot be after as_of_date")
    if valid < qdate:
        raise LifecycleEconomicsError("valid_until cannot precede quote_date")
    is_valid = valid >= asof

    if ccy != "PEN":
        fx = _positive("fx_to_pen", fx_to_pen)
        if not str(fx_source or "").strip() or not str(fx_date or "").strip():
            raise LifecycleEconomicsError("A foreign-currency quote requires sourced FX rate and date")
        try:
            fx_day = date.fromisoformat(str(fx_date))
        except (TypeError, ValueError) as exc:
            raise LifecycleEconomicsError("fx_date must be an ISO date") from exc
        if fx_day > asof or fx_day < qdate:
            raise LifecycleEconomicsError("fx_date must fall between quote_date and as_of_date")
        unit_price_pen = price * fx
    else:
        fx = 1.0
        unit_price_pen = price
        fx_day = None

    if lead_time_days is None:
        lead = None
    else:
        if isinstance(lead_time_days, bool) or int(lead_time_days) != lead_time_days or lead_time_days < 0:
            raise LifecycleEconomicsError("lead_time_days must be a non-negative integer")
        lead = int(lead_time_days)
    warranty_value = _finite("warranty_months", warranty_months)
    if isinstance(warranty_months, bool) or not warranty_value.is_integer() or warranty_value < 0:
        raise LifecycleEconomicsError("warranty_months must be a non-negative integer")
    warranty_months = int(warranty_value)

    stock = str(stock_status or "UNKNOWN").strip().upper()
    if stock not in {"IN_STOCK", "BACKORDER", "UNKNOWN", "DISCONTINUED", "NOT_AVAILABLE"}:
        raise LifecycleEconomicsError("stock_status is not a recognised controlled value")
    evidence_missing = []
    if evidence_reviewed is not True:
        evidence_missing.append("evidence_reviewed")
    if lead is None:
        evidence_missing.append("lead_time_days")
    if warranty_months <= 0:
        evidence_missing.append("warranty_months")
    if not is_valid:
        evidence_missing.append("current_valid_quote")

    if stock in {"DISCONTINUED", "NOT_AVAILABLE"}:
        status = "FAIL"
    elif evidence_missing:
        status = "HOLD"
    elif stock == "BACKORDER":
        status = "WARNING"
    elif stock == "IN_STOCK":
        status = "PASS"
    else:
        status = "HOLD"

    extended_price_pen = unit_price_pen * qty
    landed_total_pen = extended_price_pen + freight_pen + taxes_pen
    return {
        "status": status, "manufacturer": manufacturer, "mpn": mpn, "supplier": supplier,
        "offer_reference": offer_reference, "source_url": source_url, "quantity": qty,
        "unit_price_original": price, "currency_original": ccy, "fx_to_pen": fx,
        "fx_source": fx_source, "fx_date": fx_day.isoformat() if fx_day else None,
        "unit_price_pen": unit_price_pen, "extended_price_pen": extended_price_pen,
        "freight_included": freight_included, "freight_cost_pen": freight_pen,
        "taxes_included": taxes_included, "import_taxes_pen": taxes_pen,
        "landed_total_pen": landed_total_pen, "quote_date": qdate.isoformat(),
        "valid_until": valid.isoformat(), "quote_current_as_of": asof.isoformat(),
        "quote_valid": is_valid, "delivery_country": delivery_country, "incoterm": term,
        "incoterm_location": incoterm_location, "stock_status": stock, "lead_time_days": lead,
        "warranty_months": warranty_months, "evidence_reviewed": evidence_reviewed is True,
        "missing_evidence": evidence_missing,
        "warnings": [
            "Customs classification, import duties/VAT, brokerage and inland freight must be explicitly represented; this record only adds amounts entered above.",
            "Stock API snapshots are not binding supply commitments unless the offer reference and delivery terms are contractual.",
            "Warranty duration does not prove local enforceability, service response or availability of replacement parts in Peru.",
        ],
    }
