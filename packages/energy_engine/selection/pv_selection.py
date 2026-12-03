from __future__ import annotations

from collections.abc import Iterable
from typing import Any


PV_PARSER_TO_ATTRIBUTE = {
    "pv.maximum_power": "maximum_power_w",
    "pv.maximum_power_voltage": "vmp_v",
    "pv.maximum_power_current": "imp_a",
    "pv.open_circuit_voltage": "voc_v",
    "pv.short_circuit_current": "isc_a",
    "pv.power_tolerance": "power_tolerance_pct",
    "pv.cell_efficiency": "module_efficiency_pct",
    "pv.isc_temperature_coefficient": "temperature_coefficient_isc_per_k",
    "pv.voc_temperature_coefficient": "temperature_coefficient_voc_per_k",
    "pv.pmax_temperature_coefficient": "temperature_coefficient_pmax_per_k",
    "pv.noct": "noct_c",
    "pv.maximum_system_voltage": "maximum_system_voltage_v",
    "pv.maximum_series_fuse": "maximum_series_fuse_a",
    "pv.dimensions": "dimensions_mm",
    "pv.weight": "weight_kg",
    "pv.cell_count": "cell_count",
    "pv.cell_technology": "cell_technology",
    "pv.connector_type": "connector_type",
    "pv.fire_class": "fire_class",
}

PV_ATTRIBUTE_LABELS = {
    "maximum_power_w": "Potencia máxima (Pmax)",
    "vmp_v": "Tensión en máxima potencia (Vmp)",
    "imp_a": "Corriente en máxima potencia (Imp)",
    "voc_v": "Tensión de circuito abierto (Voc)",
    "isc_a": "Corriente de cortocircuito (Isc)",
    "maximum_system_voltage_v": "Tensión máxima del sistema",
    "maximum_series_fuse_a": "Fusible indicado en la ficha",
    "power_tolerance_pct": "Tolerancia de potencia",
    "module_efficiency_pct": "Eficiencia del módulo",
    "temperature_coefficient_isc_per_k": "Coeficiente térmico de Isc",
    "temperature_coefficient_voc_per_k": "Coeficiente térmico de Voc",
    "temperature_coefficient_pmax_per_k": "Coeficiente térmico de Pmax",
    "noct_c": "NOCT / NMOT",
    "dimensions_mm": "Dimensiones del módulo",
    "weight_kg": "Masa del módulo",
    "cell_technology": "Tecnología de célula",
    "cell_count": "Número de células",
    "connector_type": "Tipo de conector",
    "fire_class": "Clase de resistencia al fuego",
}

PV_ATTRIBUTE_UNITS = {
    "maximum_power_w": "W",
    "vmp_v": "V",
    "imp_a": "A",
    "voc_v": "V",
    "isc_a": "A",
    "maximum_system_voltage_v": "V",
    "maximum_series_fuse_a": "A",
    "power_tolerance_pct": "%",
    "module_efficiency_pct": "%",
    "temperature_coefficient_isc_per_k": "1/K",
    "temperature_coefficient_voc_per_k": "1/K",
    "temperature_coefficient_pmax_per_k": "1/K",
    "noct_c": "°C",
    "dimensions_mm": "mm",
    "weight_kg": "kg",
    "cell_technology": "—",
    "cell_count": "cells",
    "connector_type": "—",
    "fire_class": "—",
}


def product_record_from_candidates(
    *,
    product_id: str,
    source_file: str,
    source_sha256: str | None,
    model: str | None,
    candidates: Iterable[dict[str, Any]],
) -> dict[str, Any]:
    """Map PV parser aliases into the universal attribute IDs without losing evidence."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    source_candidates: list[dict[str, Any]] = []

    for candidate in candidates:
        parser_name = candidate.get("canonical_name")
        if not parser_name:
            continue
        attribute_id = PV_PARSER_TO_ATTRIBUTE.get(parser_name, parser_name)
        original_value = candidate.get("original_value")
        value = candidate.get("value")

        occurrence = {
            "label": PV_ATTRIBUTE_LABELS.get(attribute_id, attribute_id),
            "value": value,
            "unit": candidate.get("unit") or PV_ATTRIBUTE_UNITS.get(attribute_id),
            "verification_status": candidate.get(
                "verification_status", "UNKNOWN"
            ),
            "reference_condition": candidate.get("reference_condition"),
            "evidence_text": candidate.get("evidence_text"),
            "original_value": original_value,
            "display_value": (
                f"±{abs(float(value)):g}"
                if attribute_id == "power_tolerance_pct"
                and "±" in str(original_value or "")
                and isinstance(value, (int, float))
                else value
            ),
            "provenance": candidate.get("provenance", {}),
            "parser_attribute_name": parser_name,
        }
        grouped.setdefault(attribute_id, []).append(occurrence)
        source_candidates.append(
            {
                "canonical_name": parser_name,
                "attribute_id": attribute_id,
                **occurrence,
            }
        )

    attributes: dict[str, dict[str, Any]] = {}
    for attribute_id, occurrences in grouped.items():
        selected: dict[str, Any] | None = None
        selection_status = "UNAMBIGUOUS"

        if len(occurrences) == 1:
            selected = occurrences[0]
        else:
            stc_occurrences = [
                item for item in occurrences
                if str(item.get("reference_condition") or "").upper() == "STC"
            ]
            if len(stc_occurrences) == 1:
                selected = stc_occurrences[0]
                selection_status = "STC_SELECTED"
            else:
                values_and_units = {
                    (str(item.get("value")), str(item.get("unit")))
                    for item in occurrences
                }
                if len(values_and_units) == 1:
                    selected = occurrences[0]
                    selection_status = "IDENTICAL_DUPLICATES"
                else:
                    selection_status = "AMBIGUOUS"

        attributes[attribute_id] = {
            "label": PV_ATTRIBUTE_LABELS.get(attribute_id, attribute_id),
            "value": selected.get("value") if selected else None,
            "unit": (
                selected.get("unit")
                if selected
                else PV_ATTRIBUTE_UNITS.get(attribute_id)
            ),
            "verification_status": (
                selected.get("verification_status") if selected else "AMBIGUOUS"
            ),
            "reference_condition": (
                selected.get("reference_condition") if selected else None
            ),
            "evidence_text": selected.get("evidence_text") if selected else None,
            "original_value": selected.get("original_value") if selected else None,
            "display_value": selected.get("display_value") if selected else None,
            "provenance": selected.get("provenance", {}) if selected else {},
            "selection_status": selection_status,
            "occurrences": occurrences,
        }

    pmax = attributes.get("maximum_power_w", {}).get("value")
    numeric_pmax = float(pmax) if isinstance(pmax, (int, float)) else None

    return {
        "product_id": product_id,
        "source_file": source_file,
        "source_sha256": source_sha256,
        "model": model,
        "family": "PV_MODULE",
        "attributes": attributes,
        "source_candidates": source_candidates,
        "pmax_w": numeric_pmax,
        "offer": None,
    }


def evaluate_pv_requirements(
    product: dict[str, Any],
    requirements: dict[str, float | None],
) -> dict[str, Any]:
    """Check hard limits without upgrading unverified document candidates to PASS."""
    attributes = product.get("attributes", {})
    checks: list[dict[str, Any]] = []
    definitions = (
        ("minimum_pmax_w", "maximum_power_w", "min"),
        ("maximum_voc_v", "voc_v", "max"),
        ("maximum_isc_a", "isc_a", "max"),
        ("minimum_system_voltage_rating_v", "maximum_system_voltage_v", "min"),
        ("maximum_mass_kg", "weight_kg", "max"),
    )

    for requirement_key, attribute_id, operator in definitions:
        limit = requirements.get(requirement_key)
        if limit is None:
            continue

        attribute = attributes.get(attribute_id, {})
        raw_value = attribute.get("value")
        verification_status = attribute.get("verification_status", "UNKNOWN")

        if not isinstance(raw_value, (int, float)):
            status = "UNKNOWN"
            actual = None
        else:
            actual = float(raw_value)
            meets_limit = actual >= limit if operator == "min" else actual <= limit
            if verification_status == "UNVERIFIED_CANDIDATE":
                status = "CANDIDATE_PASS" if meets_limit else "CANDIDATE_FAIL"
            elif verification_status in {
                "VERIFIED_FROM_SOURCE",
                "OEM_DECLARED",
                "MEASURED",
            }:
                status = "PASS" if meets_limit else "FAIL"
            else:
                status = "UNKNOWN"

        checks.append(
            {
                "requirement": requirement_key,
                "attribute": attribute_id,
                "operator": operator,
                "limit": limit,
                "actual": actual,
                "verification_status": verification_status,
                "status": status,
            }
        )

    statuses = {item["status"] for item in checks}
    if "FAIL" in statuses:
        overall = "NOT_FEASIBLE"
    elif "CANDIDATE_FAIL" in statuses:
        overall = "CANDIDATE_DOES_NOT_MEET_LIMITS"
    elif "UNKNOWN" in statuses:
        overall = "NOT_VERIFIED"
    elif "CANDIDATE_PASS" in statuses:
        overall = "CANDIDATE_MEETS_LIMITS"
    elif "PASS" in statuses:
        overall = "FEASIBLE"
    else:
        overall = "NOT_EVALUATED"

    return {"status": overall, "checks": checks}


def pareto_front_capex_vs_power(
    products: Iterable[dict[str, Any]],
    requirements: dict[str, float | None] | None = None,
) -> list[str]:
    """Return non-dominated products: minimize quoted PEN price, maximize Pmax."""
    requirements = requirements or {}
    eligible: list[tuple[str, float, float]] = []

    for product in products:
        offer = product.get("offer") or {}
        price = offer.get("price_pen")
        pmax = product.get("pmax_w")
        if not isinstance(price, (int, float)) or price <= 0:
            continue
        if not isinstance(pmax, (int, float)) or pmax <= 0:
            continue
        technical_status = evaluate_pv_requirements(product, requirements)["status"]
        if technical_status not in {
            "FEASIBLE",
            "CANDIDATE_MEETS_LIMITS",
            "NOT_EVALUATED",
        }:
            continue
        eligible.append((str(product["product_id"]), float(price), float(pmax)))

    front: list[str] = []
    for candidate_id, candidate_price, candidate_power in eligible:
        dominated = any(
            other_id != candidate_id
            and other_price <= candidate_price
            and other_power >= candidate_power
            and (other_price < candidate_price or other_power > candidate_power)
            for other_id, other_price, other_power in eligible
        )
        if not dominated:
            front.append(candidate_id)
    return front


def build_pv_comparison_rows(
    products: Iterable[dict[str, Any]],
    requirements: dict[str, float | None] | None = None,
) -> list[dict[str, Any]]:
    requirements = requirements or {}
    rows: list[dict[str, Any]] = []
    for product in products:
        attributes = product.get("attributes", {})
        offer = product.get("offer") or {}
        price = offer.get("price_pen")
        pmax = product.get("pmax_w")
        technical = evaluate_pv_requirements(product, requirements)
        rows.append(
            {
                "Marca": product.get("brand") or "No indicada",
                "Fabricante": product.get("manufacturer") or "No indicado",
                "Modelo / MPN": product.get("model") or "Modelo no identificado",
                "Documento": product.get("source_file"),
                "Pmax (W)": pmax,
                "Tolerancia (%)": (
                    attributes.get("power_tolerance_pct", {}).get("display_value")
                    or attributes.get("power_tolerance_pct", {}).get("value")
                ),
                "Vmp (V)": attributes.get("vmp_v", {}).get("value"),
                "Imp (A)": attributes.get("imp_a", {}).get("value"),
                "Voc (V)": attributes.get("voc_v", {}).get("value"),
                "Isc (A)": attributes.get("isc_a", {}).get("value"),
                "Tensión máxima del sistema (V)": (
                    attributes.get("maximum_system_voltage_v", {}).get("value")
                ),
                "Fusible indicado (A)": (
                    attributes.get("maximum_series_fuse_a", {}).get("value")
                ),
                "Masa (kg)": attributes.get("weight_kg", {}).get("value"),
                "Dimensiones (mm)": attributes.get("dimensions_mm", {}).get("value"),
                "Tecnología celular": attributes.get("cell_technology", {}).get("value"),
                "Número de células": attributes.get("cell_count", {}).get("value"),
                "Conector": attributes.get("connector_type", {}).get("value"),
                "Eficiencia de módulo (%)": attributes.get("module_efficiency_pct", {}).get("value"),
                "Clase de fuego": attributes.get("fire_class", {}).get("value"),
                "NOCT / NMOT (°C)": attributes.get("noct_c", {}).get("value"),
                "Coef. temp. Voc (1/K)": attributes.get("temperature_coefficient_voc_per_k", {}).get("value"),
                "Coef. temp. Isc (1/K)": attributes.get("temperature_coefficient_isc_per_k", {}).get("value"),
                "Coef. temp. Pmax (1/K)": attributes.get("temperature_coefficient_pmax_per_k", {}).get("value"),
                "Precio (PEN)": price,
                "PEN/W": round(float(price) / float(pmax), 4)
                if isinstance(price, (int, float))
                and isinstance(pmax, (int, float))
                and pmax > 0
                else None,
                "Garantía (años)": offer.get("warranty_years"),
                "Vendedor": offer.get("seller"),
                "Referencia de oferta": offer.get("source_reference"),
                "Base del precio": offer.get("price_basis"),
                "Fecha de precio": offer.get("price_date"),
                "Disponibilidad": offer.get("availability"),
                "Evaluación técnica": technical["status"],
            }
        )
    return rows


def rank_pv_pareto_front(
    products: Iterable[dict[str, Any]],
    front_ids: set[str],
    cost_weight_percent: float = 50.0,
) -> list[dict[str, Any]]:
    """Rank Pareto alternatives by transparent normalized price and rated power."""
    if not 0.0 <= cost_weight_percent <= 100.0:
        raise ValueError("cost_weight_percent must be between 0 and 100")

    alternatives: list[tuple[dict[str, Any], float, float]] = []
    for product in products:
        if str(product.get("product_id")) not in front_ids:
            continue
        offer = product.get("offer") or {}
        price = offer.get("price_pen")
        pmax = product.get("pmax_w")
        if (
            isinstance(price, (int, float))
            and price > 0
            and isinstance(pmax, (int, float))
            and pmax > 0
        ):
            alternatives.append((product, float(price), float(pmax)))

    if not alternatives:
        return []

    prices = [item[1] for item in alternatives]
    powers = [item[2] for item in alternatives]
    min_price, max_price = min(prices), max(prices)
    min_power, max_power = min(powers), max(powers)
    cost_weight = cost_weight_percent / 100.0
    power_weight = 1.0 - cost_weight

    ranked: list[dict[str, Any]] = []
    for product, price, pmax in alternatives:
        cost_score = (
            1.0 if max_price == min_price
            else (max_price - price) / (max_price - min_price)
        )
        power_score = (
            1.0 if max_power == min_power
            else (pmax - min_power) / (max_power - min_power)
        )
        total_score = cost_weight * cost_score + power_weight * power_score
        ranked.append(
            {
                "product_id": product["product_id"],
                "model": product.get("model"),
                "price_pen": price,
                "pmax_w": pmax,
                "price_per_w": price / pmax,
                "cost_score": cost_score,
                "power_score": power_score,
                "total_score": total_score,
                "cost_weight_percent": cost_weight_percent,
                "power_weight_percent": 100.0 - cost_weight_percent,
            }
        )

    ranked.sort(
        key=lambda item: (
            -item["total_score"],
            item["price_pen"],
            -item["pmax_w"],
        )
    )
    return ranked
