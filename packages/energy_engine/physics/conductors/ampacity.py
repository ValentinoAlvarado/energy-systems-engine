from __future__ import annotations

import math
from typing import Any


class AmpacityCalculationError(ValueError):
    """Invalid conductor ampacity, correction factor or selection candidate."""


def _finite(name: str, value: Any) -> float:
    if isinstance(value, bool):
        raise AmpacityCalculationError(f"{name} must be a finite number")
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise AmpacityCalculationError(f"{name} must be a finite number") from exc
    if not math.isfinite(result):
        raise AmpacityCalculationError(f"{name} must be a finite number")
    return result


def _positive(name: str, value: Any) -> float:
    result = _finite(name, value)
    if result <= 0:
        raise AmpacityCalculationError(f"{name} must be greater than zero")
    return result


def normative_evidence_status(evidence: dict[str, Any] | None) -> dict[str, Any]:
    """Check supplied normative factor/table provenance, not legal applicability."""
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
    """Apply explicit installation/ambient factors; no universal defaults are embedded."""
    base = _positive("base_ampacity_a", base_ampacity_a)
    if not isinstance(correction_factors, dict) or not correction_factors:
        raise AmpacityCalculationError("At least one explicit correction factor is required")
    factors: dict[str, float] = {}
    for name, raw in correction_factors.items():
        token = str(name).strip()
        if not token:
            raise AmpacityCalculationError("Correction factor names cannot be empty")
        factors[token] = _positive(f"correction_factor[{token}]", raw)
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
            "All factors refer to the same conductor construction and installation scenario.",
            "Factors come from the governing standard/OEM data; none are defaulted by this engine.",
            "The base ampacity row is valid only for its declared reference installation conditions.",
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
    """Evaluate Ib <= In <= Iz and optionally I2 <= k2*Iz with explicit device inputs."""
    ib = _positive("design_current_a", design_current_a)
    inn = _positive("protective_device_rating_a", protective_device_rating_a)
    iz = _positive("corrected_ampacity_a", corrected_ampacity_a)
    checks = [
        {"criterion": "Ib <= In", "actual": ib, "limit": inn, "status": "PASS" if ib <= inn else "FAIL"},
        {"criterion": "In <= Iz", "actual": inn, "limit": iz, "status": "PASS" if inn <= iz else "FAIL"},
    ]
    extra_missing: list[str] = []
    if conventional_operating_current_a is not None or conventional_operating_factor is not None:
        if conventional_operating_current_a is None:
            extra_missing.append("conventional_operating_current_a")
        if conventional_operating_factor is None:
            extra_missing.append("conventional_operating_factor")
        if not extra_missing:
            i2 = _positive("conventional_operating_current_a", conventional_operating_current_a)
            k2 = _positive("conventional_operating_factor", conventional_operating_factor)
            checks.append({
                "criterion": "I2 <= k2 * Iz", "actual": i2, "limit": k2 * iz,
                "factor": k2, "status": "PASS" if i2 <= k2 * iz else "FAIL",
            })
    evidence = normative_evidence_status(normative_evidence)
    calculation = "FAIL" if any(item["status"] == "FAIL" for item in checks) else "PASS"
    release = calculation if evidence["status"] == "PASS" and not extra_missing else "HOLD"
    return {
        "calculation_status": calculation, "release_status": release, "checks": checks,
        "missing": extra_missing + (evidence["missing"] if release == "HOLD" else []),
        "normative_evidence": evidence, "design_current_a": ib,
        "device_rating_a": inn, "corrected_ampacity_a": iz,
    }


def evaluate_conductor_candidate(
    *,
    section_mm2: float,
    base_ampacity_a: float,
    correction_factors: dict[str, float],
    design_current_a: float,
    protective_device_rating_a: float,
    voltage_drop_pct: float | None,
    maximum_voltage_drop_pct: float | None,
    required_short_circuit_section_mm2: float | None,
    normative_evidence: dict[str, Any] | None,
) -> dict[str, Any]:
    """Evaluate one candidate against explicit ampacity, drop and short-circuit criteria."""
    section = _positive("section_mm2", section_mm2)
    ampacity = corrected_ampacity(base_ampacity_a, correction_factors, normative_evidence=normative_evidence)
    overload = check_conductor_overload_coordination(
        design_current_a=design_current_a,
        protective_device_rating_a=protective_device_rating_a,
        corrected_ampacity_a=ampacity["corrected_ampacity_a"],
        normative_evidence=normative_evidence,
    )
    checks: list[dict[str, Any]] = [
        {"criterion": "ampacity/overload coordination", "status": overload["calculation_status"]}
    ]
    if voltage_drop_pct is None or maximum_voltage_drop_pct is None:
        checks.append({"criterion": "voltage drop", "status": "HOLD", "reason": "Missing actual and project maximum voltage drop."})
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
    release = numeric if numeric in {"PASS", "FAIL"} and ampacity["release_status"] == "PASS" else "HOLD"
    return {
        "section_mm2": section, "base_ampacity_a": float(base_ampacity_a),
        "corrected_ampacity_a": ampacity["corrected_ampacity_a"],
        "checks": checks, "calculation_status": numeric, "release_status": release,
        "normative_evidence": ampacity["normative_evidence"],
    }


def rank_conductor_candidates(
    candidates: list[dict[str, Any]],
    *,
    correction_factors: dict[str, float],
    design_current_a: float,
    protective_device_rating_a: float,
    maximum_voltage_drop_pct: float,
    required_short_circuit_section_mm2: float,
    normative_evidence: dict[str, Any] | None,
) -> dict[str, Any]:
    """Rank only supplied standard/OEM candidate rows; never imports a hidden ampacity table."""
    if not candidates:
        return {"status": "HOLD", "selected": None, "candidates": [], "reason": "No candidate sections/table rows supplied."}
    evaluated: list[dict[str, Any]] = []
    for item in candidates:
        if not isinstance(item, dict):
            raise AmpacityCalculationError("Each conductor candidate must be an object")
        required = ("section_mm2", "base_ampacity_a", "voltage_drop_pct")
        missing = [key for key in required if item.get(key) is None]
        if missing:
            evaluated.append({"candidate": item, "status": "HOLD", "missing": missing})
            continue
        report = evaluate_conductor_candidate(
            section_mm2=item["section_mm2"], base_ampacity_a=item["base_ampacity_a"],
            correction_factors=correction_factors, design_current_a=design_current_a,
            protective_device_rating_a=protective_device_rating_a,
            voltage_drop_pct=item["voltage_drop_pct"], maximum_voltage_drop_pct=maximum_voltage_drop_pct,
            required_short_circuit_section_mm2=required_short_circuit_section_mm2,
            normative_evidence=normative_evidence,
        )
        report["candidate_source"] = item.get("source")
        evaluated.append(report)
    admissible = [item for item in evaluated if item.get("calculation_status") == "PASS"]
    admissible.sort(key=lambda item: item["section_mm2"])
    selected = admissible[0] if admissible else None
    status = "HOLD" if selected is None else "PASS" if selected["release_status"] == "PASS" else "HOLD"
    return {
        "status": status, "selected": selected, "candidates": evaluated,
        "selection_policy": "Smallest supplied section satisfying every numeric criterion; reviewed normative evidence is also required.",
        "not_selected_reason": None if selected else "No supplied candidate satisfies all complete numeric criteria.",
    }
