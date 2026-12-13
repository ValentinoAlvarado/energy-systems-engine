from __future__ import annotations

import math
from typing import Any


class AmpacityCalculationError(ValueError):
    """Invalid conductor ampacity, correction factor or candidate input."""


def _finite(name: str, value: Any) -> float:
    if isinstance(value, bool):
        raise AmpacityCalculationError(f"{name} must be a finite number")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise AmpacityCalculationError(f"{name} must be a finite number") from exc
    if not math.isfinite(number):
        raise AmpacityCalculationError(f"{name} must be a finite number")
    return number


def _positive(name: str, value: Any) -> float:
    number = _finite(name, value)
    if number <= 0:
        raise AmpacityCalculationError(f"{name} must be greater than zero")
    return number


def normative_evidence_status(evidence: dict[str, Any] | None) -> dict[str, Any]:
    """Check provenance completeness, not the correctness/legal adoption of the source."""
    record = evidence if isinstance(evidence, dict) else {}
    required = (
        "jurisdiction", "standard", "edition", "clause_or_table", "document",
        "page", "source_url", "reviewed_by_engineering", "reviewer_id", "review_date",
    )
    missing = [key for key in required if record.get(key) in (None, "")]
    if record.get("reviewed_by_engineering") is not True and "reviewed_by_engineering" not in missing:
        missing.append("reviewed_by_engineering")
    return {
        "status": "PASS" if not missing else "HOLD",
        "missing": missing,
        "evidence": {key: record.get(key) for key in required if key in record},
        "disclaimer": "Metadata completeness is not a legal or technical approval of the cited source.",
    }


def corrected_ampacity(
    base_ampacity_a: float,
    correction_factors: dict[str, float],
    *,
    normative_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Apply explicit standard/OEM factors to a supplied base ampacity table row."""
    base = _positive("base_ampacity_a", base_ampacity_a)
    if not isinstance(correction_factors, dict) or not correction_factors:
        raise AmpacityCalculationError("At least one explicit correction factor is required")
    factors: dict[str, float] = {}
    for name, raw in correction_factors.items():
        key = str(name).strip()
        if not key:
            raise AmpacityCalculationError("Correction factor names cannot be empty")
        factors[key] = _positive(f"correction_factor[{key}]", raw)
    product = math.prod(factors.values())
    if not math.isfinite(product) or product <= 0:
        raise AmpacityCalculationError("Correction factor product is invalid")
    evidence = normative_evidence_status(normative_evidence)
    return {
        "calculation_status": "CALCULATED",
        "release_status": evidence["status"],
        "base_ampacity_a": base,
        "correction_factors": factors,
        "correction_factor_product": product,
        "corrected_ampacity_a": base * product,
        "normative_evidence": evidence,
        "assumptions": [
            "All factors refer to the same conductor, insulation and installation scenario.",
            "Factors come from the governing standard/OEM table; this engine supplies no generic default.",
            "The base ampacity row is valid only for its declared reference conditions.",
        ],
    }


def check_conductor_overload_coordination(
    *,
    design_current_a: float,
    protective_device_rating_a: float,
    corrected_ampacity_a: float,
    conventional_operating_current_a: float | None = None,
    conventional_operating_factor: float | None = None,
    normative_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Check Ib <= In <= Iz and the device-specific I2 <= k2*Iz criterion.

    Missing I2/k2 never silently skips the second criterion: it produces HOLD.
    """
    ib = _positive("design_current_a", design_current_a)
    inn = _positive("protective_device_rating_a", protective_device_rating_a)
    iz = _positive("corrected_ampacity_a", corrected_ampacity_a)
    checks = [
        {"criterion": "Ib <= In", "actual": ib, "limit": inn, "status": "PASS" if ib <= inn else "FAIL"},
        {"criterion": "In <= Iz", "actual": inn, "limit": iz, "status": "PASS" if inn <= iz else "FAIL"},
    ]
    missing: list[str] = []
    if conventional_operating_current_a is None:
        missing.append("conventional_operating_current_a")
    if conventional_operating_factor is None:
        missing.append("conventional_operating_factor")
    if not missing:
        i2 = _positive("conventional_operating_current_a", conventional_operating_current_a)
        k2 = _positive("conventional_operating_factor", conventional_operating_factor)
        checks.append({
            "criterion": "I2 <= k2 * Iz",
            "actual": i2,
            "limit": k2 * iz,
            "factor": k2,
            "status": "PASS" if i2 <= k2 * iz else "FAIL",
        })
    evidence = normative_evidence_status(normative_evidence)
    numeric = "FAIL" if any(item["status"] == "FAIL" for item in checks) else "HOLD" if missing else "PASS"
    release = "FAIL" if numeric == "FAIL" else "PASS" if numeric == "PASS" and evidence["status"] == "PASS" else "HOLD"
    return {
        "calculation_status": numeric,
        "release_status": release,
        "checks": checks,
        "missing": missing + (evidence["missing"] if evidence["status"] != "PASS" else []),
        "design_current_a": ib,
        "device_rating_a": inn,
        "corrected_ampacity_a": iz,
        "normative_evidence": evidence,
    }


def evaluate_conductor_candidate(
    *,
    section_mm2: float,
    base_ampacity_a: float,
    correction_factors: dict[str, float],
    design_current_a: float,
    protective_device_rating_a: float,
    conventional_operating_current_a: float | None,
    conventional_operating_factor: float | None,
    voltage_drop_pct: float | None,
    maximum_voltage_drop_pct: float | None,
    required_short_circuit_section_mm2: float | None,
    normative_evidence: dict[str, Any] | None,
) -> dict[str, Any]:
    """Evaluate one supplied section against overload, voltage drop and thermal fault withstand."""
    section = _positive("section_mm2", section_mm2)
    ampacity = corrected_ampacity(base_ampacity_a, correction_factors, normative_evidence=normative_evidence)
    overload = check_conductor_overload_coordination(
        design_current_a=design_current_a,
        protective_device_rating_a=protective_device_rating_a,
        corrected_ampacity_a=ampacity["corrected_ampacity_a"],
        conventional_operating_current_a=conventional_operating_current_a,
        conventional_operating_factor=conventional_operating_factor,
        normative_evidence=normative_evidence,
    )
    checks: list[dict[str, Any]] = [{
        "criterion": "overload coordination (Ib/In/Iz/I2)",
        "status": overload["calculation_status"],
        "details": overload["checks"],
    }]
    if voltage_drop_pct is None or maximum_voltage_drop_pct is None:
        checks.append({"criterion": "voltage drop", "status": "HOLD", "reason": "Missing calculated drop or project limit."})
    else:
        actual = _finite("voltage_drop_pct", voltage_drop_pct)
        limit = _positive("maximum_voltage_drop_pct", maximum_voltage_drop_pct)
        checks.append({"criterion": "voltage drop", "actual_pct": actual, "limit_pct": limit, "status": "PASS" if actual <= limit else "FAIL"})
    if required_short_circuit_section_mm2 is None:
        checks.append({"criterion": "short-circuit thermal withstand", "status": "HOLD", "reason": "Missing adiabatic minimum section."})
    else:
        required = _positive("required_short_circuit_section_mm2", required_short_circuit_section_mm2)
        checks.append({"criterion": "short-circuit thermal withstand", "required_section_mm2": required, "selected_section_mm2": section, "status": "PASS" if section >= required else "FAIL"})
    statuses = {item["status"] for item in checks}
    numeric = "FAIL" if "FAIL" in statuses else "HOLD" if "HOLD" in statuses else "PASS"
    if numeric == "FAIL":
        release = "FAIL"
    elif numeric == "PASS" and ampacity["release_status"] == "PASS" and overload["release_status"] == "PASS":
        release = "PASS"
    else:
        release = "HOLD"
    return {
        "section_mm2": section,
        "base_ampacity_a": float(base_ampacity_a),
        "corrected_ampacity_a": ampacity["corrected_ampacity_a"],
        "checks": checks,
        "calculation_status": numeric,
        "release_status": release,
        "normative_evidence": ampacity["normative_evidence"],
    }


def rank_conductor_candidates(
    candidates: list[dict[str, Any]],
    *,
    correction_factors: dict[str, float],
    design_current_a: float,
    protective_device_rating_a: float,
    conventional_operating_current_a: float | None,
    conventional_operating_factor: float | None,
    maximum_voltage_drop_pct: float,
    required_short_circuit_section_mm2: float,
    normative_evidence: dict[str, Any] | None,
) -> dict[str, Any]:
    """Rank only supplied standard/OEM candidates; never imports or infers a hidden table."""
    if not candidates:
        return {"status": "HOLD", "selected": None, "candidates": [], "reason": "No candidate table rows supplied."}
    evaluated: list[dict[str, Any]] = []
    for item in candidates:
        if not isinstance(item, dict):
            raise AmpacityCalculationError("Each conductor candidate must be an object")
        missing = [key for key in ("section_mm2", "base_ampacity_a", "voltage_drop_pct", "source") if item.get(key) is None or item.get(key) == ""]
        if missing:
            evaluated.append({"candidate": item, "status": "HOLD", "missing": missing})
            continue
        report = evaluate_conductor_candidate(
            section_mm2=item["section_mm2"],
            base_ampacity_a=item["base_ampacity_a"],
            correction_factors=correction_factors,
            design_current_a=design_current_a,
            protective_device_rating_a=protective_device_rating_a,
            conventional_operating_current_a=conventional_operating_current_a,
            conventional_operating_factor=conventional_operating_factor,
            voltage_drop_pct=item["voltage_drop_pct"],
            maximum_voltage_drop_pct=maximum_voltage_drop_pct,
            required_short_circuit_section_mm2=required_short_circuit_section_mm2,
            normative_evidence=normative_evidence,
        )
        report["candidate_source"] = item.get("source")
        evaluated.append(report)
    admissible = [item for item in evaluated if item.get("calculation_status") == "PASS"]
    admissible.sort(key=lambda item: item["section_mm2"])
    selected = admissible[0] if admissible else None
    return {
        "status": "PASS" if selected and selected["release_status"] == "PASS" else "HOLD",
        "selected": selected,
        "candidates": evaluated,
        "selection_policy": "Smallest supplied section satisfying every numeric criterion and reviewed normative evidence.",
        "not_selected_reason": None if selected else "No supplied candidate passes all complete criteria.",
    }
