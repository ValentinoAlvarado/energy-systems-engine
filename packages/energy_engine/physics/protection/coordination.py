from __future__ import annotations

import math
from typing import Any


class ProtectionCalculationError(ValueError):
    """Invalid protection, fault-current or conductor withstand input."""


def _finite(name: str, value: Any) -> float:
    if isinstance(value, bool):
        raise ProtectionCalculationError(f"{name} must be finite")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ProtectionCalculationError(f"{name} must be finite") from exc
    if not math.isfinite(number):
        raise ProtectionCalculationError(f"{name} must be finite")
    return number


def _positive(name: str, value: Any) -> float:
    number = _finite(name, value)
    if number <= 0:
        raise ProtectionCalculationError(f"{name} must be greater than zero")
    return number


def calculate_thevenin_fault_current(*, voltage_v: float, resistance_ohm: float, reactance_ohm: float = 0.0) -> dict[str, float]:
    """Single-source prospective fault current using supplied Thevenin loop impedance."""
    voltage = _positive("voltage_v", voltage_v)
    resistance = _finite("resistance_ohm", resistance_ohm)
    reactance = _finite("reactance_ohm", reactance_ohm)
    if resistance < 0 or reactance < 0:
        raise ProtectionCalculationError("Resistance and reactance magnitudes cannot be negative")
    impedance = math.hypot(resistance, reactance)
    if impedance <= 0:
        raise ProtectionCalculationError("Thevenin impedance must be greater than zero")
    return {
        "voltage_v": voltage, "resistance_ohm": resistance, "reactance_ohm": reactance,
        "impedance_ohm": impedance, "prospective_fault_current_a": voltage / impedance,
    }


def calculate_dc_fault_current(
    *,
    source_voltage_v: float,
    battery_internal_resistance_ohm: float,
    conductor_loop_resistance_ohm: float,
    busbar_and_contact_resistance_ohm: float = 0.0,
) -> dict[str, float]:
    """Resistive DC fault estimate from explicit battery, conductor and contact resistances."""
    voltage = _positive("source_voltage_v", source_voltage_v)
    values = {
        "battery_internal_resistance_ohm": battery_internal_resistance_ohm,
        "conductor_loop_resistance_ohm": conductor_loop_resistance_ohm,
        "busbar_and_contact_resistance_ohm": busbar_and_contact_resistance_ohm,
    }
    resistance = 0.0
    for name, value in values.items():
        number = _finite(name, value)
        if number < 0:
            raise ProtectionCalculationError(f"{name} cannot be negative")
        resistance += number
    if resistance <= 0:
        raise ProtectionCalculationError("Total DC source/loop resistance must be greater than zero")
    return {"source_voltage_v": voltage, "total_loop_resistance_ohm": resistance, "prospective_fault_current_a": voltage / resistance}


def adiabatic_minimum_conductor_section(
    *, fault_current_a: float, clearing_time_s: float, thermal_k_a_sqrt_s_per_mm2: float
) -> dict[str, float]:
    """S >= I*sqrt(t)/k; k must be sourced for actual material/insulation and initial/final temperatures."""
    current = _positive("fault_current_a", fault_current_a)
    time = _positive("clearing_time_s", clearing_time_s)
    k_value = _positive("thermal_k_a_sqrt_s_per_mm2", thermal_k_a_sqrt_s_per_mm2)
    section = current * math.sqrt(time) / k_value
    return {"required_section_mm2": section, "fault_current_a": current, "clearing_time_s": time, "thermal_k": k_value, "equation": "S_min = I_fault * sqrt(t_clear) / k"}


def check_overcurrent_device(
    *,
    design_current_a: float,
    device_rated_current_a: float,
    conductor_corrected_ampacity_a: float,
    prospective_fault_current_a: float,
    device_breaking_capacity_a: float,
    conventional_operating_current_a: float | None = None,
    conventional_operating_factor: float | None = None,
    normative_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Check overload coordination and interrupting capacity using explicit device/standard inputs."""
    ib = _positive("design_current_a", design_current_a)
    inn = _positive("device_rated_current_a", device_rated_current_a)
    iz = _positive("conductor_corrected_ampacity_a", conductor_corrected_ampacity_a)
    ik = _positive("prospective_fault_current_a", prospective_fault_current_a)
    icu = _positive("device_breaking_capacity_a", device_breaking_capacity_a)
    checks = [
        {"criterion": "Ib <= In", "actual": ib, "limit": inn, "status": "PASS" if ib <= inn else "FAIL"},
        {"criterion": "In <= Iz", "actual": inn, "limit": iz, "status": "PASS" if inn <= iz else "FAIL"},
        {"criterion": "Icu/Icn >= Ik", "actual": icu, "limit": ik, "status": "PASS" if icu >= ik else "FAIL"},
    ]
    missing: list[str] = []
    if conventional_operating_current_a is not None or conventional_operating_factor is not None:
        if conventional_operating_current_a is None:
            missing.append("conventional_operating_current_a")
        if conventional_operating_factor is None:
            missing.append("conventional_operating_factor")
        if not missing:
            i2 = _positive("conventional_operating_current_a", conventional_operating_current_a)
            factor = _positive("conventional_operating_factor", conventional_operating_factor)
            checks.append({"criterion": "I2 <= k2*Iz", "actual": i2, "limit": factor * iz, "factor": factor, "status": "PASS" if i2 <= factor * iz else "FAIL"})
    evidence = normative_evidence if isinstance(normative_evidence, dict) else {}
    evidence_required = (
        "jurisdiction", "standard", "edition", "clause_or_table", "document", "page",
        "source_url", "device_standard", "device_category", "reviewed_by_engineering",
        "reviewer_id", "review_date",
    )
    evidence_missing = [key for key in evidence_required if evidence.get(key) in (None, "")]
    if evidence.get("reviewed_by_engineering") is not True:
        evidence_missing.append("reviewed_by_engineering")
    numeric_status = "FAIL" if any(item["status"] == "FAIL" for item in checks) else "PASS"
    release_status = numeric_status if not missing and not evidence_missing else "HOLD"
    return {
        "calculation_status": numeric_status, "release_status": release_status, "checks": checks,
        "missing": missing + evidence_missing, "evidence": {key: evidence.get(key) for key in evidence_required if key in evidence},
    }


def check_gpv_string_fuse(
    *,
    fuse_category: str,
    fuse_rated_current_a: float,
    module_maximum_series_fuse_a: float,
    string_design_current_a: float,
    string_cold_voc_v: float,
    fuse_rated_voltage_dc_v: float,
    maximum_reverse_fault_current_a: float,
    fuse_breaking_capacity_dc_a: float,
    normative_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Basic gPV application screen; time-current, I²t and complete array study are separate."""
    category = str(fuse_category or "").strip().casefold()
    ir = _positive("fuse_rated_current_a", fuse_rated_current_a)
    module_max = _positive("module_maximum_series_fuse_a", module_maximum_series_fuse_a)
    design = _positive("string_design_current_a", string_design_current_a)
    voc = _positive("string_cold_voc_v", string_cold_voc_v)
    voltage = _positive("fuse_rated_voltage_dc_v", fuse_rated_voltage_dc_v)
    reverse = _finite("maximum_reverse_fault_current_a", maximum_reverse_fault_current_a)
    breaking = _positive("fuse_breaking_capacity_dc_a", fuse_breaking_capacity_dc_a)
    if reverse < 0:
        raise ProtectionCalculationError("maximum_reverse_fault_current_a cannot be negative")
    checks = [
        {"criterion": "Fuse category gPV", "actual": category, "status": "PASS" if category == "gpv" else "FAIL"},
        {"criterion": "Fuse rated current not above module max series fuse", "actual": ir, "limit": module_max, "status": "PASS" if ir <= module_max else "FAIL"},
        {"criterion": "Fuse rated voltage >= cold string Voc", "actual": voltage, "limit": voc, "status": "PASS" if voltage >= voc else "FAIL"},
        {"criterion": "Fuse breaking capacity >= reverse fault current", "actual": breaking, "limit": reverse, "status": "PASS" if breaking >= reverse else "FAIL"},
        {"criterion": "Fuse rated current >= string design current", "actual": ir, "limit": design, "status": "PASS" if ir >= design else "FAIL"},
    ]
    evidence = normative_evidence if isinstance(normative_evidence, dict) else {}
    required = ("jurisdiction", "standard", "edition", "clause_or_table", "document", "page", "source_url", "reviewed_by_engineering", "reviewer_id", "review_date")
    missing = [key for key in required if evidence.get(key) in (None, "")]
    if evidence.get("reviewed_by_engineering") is not True:
        missing.append("reviewed_by_engineering")
    numeric = "FAIL" if any(item["status"] == "FAIL" for item in checks) else "PASS"
    return {
        "calculation_status": numeric, "release_status": numeric if not missing else "HOLD",
        "checks": checks, "missing_evidence": missing,
        "warning": "This screen does not verify time-current behavior, fuse I²t, conductor thermal coordination, touch-safe installation or the complete PV reverse-current case.",
    }


def _interpolate_curve(points: list[dict[str, float]], current_a: float) -> float:
    ordered = sorted(points, key=lambda item: float(item["current_a"]))
    if not ordered:
        raise ProtectionCalculationError("Time-current curve is empty")
    currents = [float(item["current_a"]) for item in ordered]
    if any(right <= left for left, right in zip(currents, currents[1:])):
        raise ProtectionCalculationError("Time-current curve current coordinates must be unique and strictly increasing")
    if current_a < float(ordered[0]["current_a"]) or current_a > float(ordered[-1]["current_a"]):
        raise ProtectionCalculationError("Current lies outside the supplied time-current curve")
    for left, right in zip(ordered, ordered[1:]):
        x0, x1 = float(left["current_a"]), float(right["current_a"])
        if x0 <= current_a <= x1:
            y0, y1 = float(left["time_s"]), float(right["time_s"])
            ratio = (current_a - x0) / (x1 - x0)
            if min(x0, x1, y0, y1) <= 0:
                raise ProtectionCalculationError("Curve coordinates must be positive")
            return math.exp(math.log(y0) + ratio * (math.log(y1) - math.log(y0)))
    return float(ordered[-1]["time_s"])


def check_time_current_selectivity(
    *,
    downstream_curve: list[dict[str, float]],
    upstream_curve: list[dict[str, float]],
    fault_current_range_a: tuple[float, float],
    minimum_time_separation_s: float,
    sample_count: int = 25,
    curve_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Screen selectivity using supplied OEM curve points, sampling only inside their domain."""
    if not isinstance(fault_current_range_a, (tuple, list)) or len(fault_current_range_a) != 2:
        raise ProtectionCalculationError("fault_current_range_a must contain exactly [minimum, maximum]")
    lower = _positive("fault_current_min_a", fault_current_range_a[0])
    upper = _positive("fault_current_max_a", fault_current_range_a[1])
    if upper <= lower:
        raise ProtectionCalculationError("Fault-current maximum must exceed minimum")
    margin = _finite("minimum_time_separation_s", minimum_time_separation_s)
    if margin < 0:
        raise ProtectionCalculationError("Minimum time separation cannot be negative")
    if isinstance(sample_count, bool) or int(sample_count) != sample_count or sample_count < 2:
        raise ProtectionCalculationError("sample_count must be an integer >= 2")
    samples = []
    for index in range(int(sample_count)):
        current = lower + (upper - lower) * index / (int(sample_count) - 1)
        downstream = _interpolate_curve(downstream_curve, current)
        upstream = _interpolate_curve(upstream_curve, current)
        separation = upstream - downstream
        samples.append({"current_a": current, "downstream_time_s": downstream, "upstream_time_s": upstream, "separation_s": separation, "status": "PASS" if separation >= margin else "FAIL"})
    failed = any(item["status"] == "FAIL" for item in samples)
    evidence = curve_evidence if isinstance(curve_evidence, dict) else {}
    required = ("downstream_document", "downstream_revision", "upstream_document", "upstream_revision", "source_url", "page_or_curve_id", "reviewed_by_engineering", "reviewer_id", "review_date")
    missing = [key for key in required if evidence.get(key) in (None, "")]
    if evidence.get("reviewed_by_engineering") is not True:
        missing.append("reviewed_by_engineering")
    calculation = "FAIL" if failed else "PASS"
    return {
        "calculation_status": calculation,
        "release_status": "FAIL" if failed and not missing else "PASS" if not failed and not missing else "HOLD",
        "samples": samples,
        "minimum_observed_separation_s": min(item["separation_s"] for item in samples),
        "missing_evidence": missing,
        "interpolation": "piecewise log-log between supplied OEM/verified curve points; no extrapolation",
    }


def check_tt_earth_fault_protection(
    *,
    earth_electrode_resistance_ohm: float,
    residual_device_trip_current_a: float,
    allowable_touch_voltage_v: float,
    normative_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Check the declared TT touch-voltage criterion RA*IΔn <= UL; not electrode or trip-time design."""
    ra = _positive("earth_electrode_resistance_ohm", earth_electrode_resistance_ohm)
    residual = _positive("residual_device_trip_current_a", residual_device_trip_current_a)
    touch_limit = _positive("allowable_touch_voltage_v", allowable_touch_voltage_v)
    product = ra * residual
    calculation = "PASS" if product <= touch_limit else "FAIL"
    evidence = normative_evidence if isinstance(normative_evidence, dict) else {}
    required = (
        "jurisdiction", "standard", "edition", "clause_or_table", "document", "page", "source_url",
        "reviewed_by_engineering", "reviewer_id", "review_date", "electrode_measurement_method", "residual_device_model",
    )
    missing = [key for key in required if evidence.get(key) in (None, "")]
    if evidence.get("reviewed_by_engineering") is not True and "reviewed_by_engineering" not in missing:
        missing.append("reviewed_by_engineering")
    return {
        "calculation_status": calculation, "release_status": calculation if not missing else "HOLD",
        "criterion": "RA * IΔn <= UL", "earth_electrode_resistance_ohm": ra,
        "residual_device_trip_current_a": residual, "calculated_touch_voltage_v": product,
        "allowable_touch_voltage_v": touch_limit, "missing_evidence": missing,
        "warning": "Does not verify actual fault-loop disconnection time, electrode seasonal variation, conductor continuity or the complete TT earthing design.",
    }


def check_tn_fault_loop_disconnection(
    *,
    nominal_phase_to_earth_voltage_v: float,
    measured_fault_loop_impedance_ohm: float,
    protective_device_operating_current_a: float,
    maximum_disconnection_time_s: float,
    device_time_at_fault_current_s: float,
    normative_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Check TN loop impedance and supplied device time-current operating point."""
    u0 = _positive("nominal_phase_to_earth_voltage_v", nominal_phase_to_earth_voltage_v)
    zs = _positive("measured_fault_loop_impedance_ohm", measured_fault_loop_impedance_ohm)
    ia = _positive("protective_device_operating_current_a", protective_device_operating_current_a)
    tmax = _positive("maximum_disconnection_time_s", maximum_disconnection_time_s)
    tactual = _positive("device_time_at_fault_current_s", device_time_at_fault_current_s)
    fault_current = u0 / zs
    checks = [
        {"criterion": "Zs <= U0 / Ia", "actual": zs, "limit": u0 / ia, "status": "PASS" if zs <= u0 / ia else "FAIL"},
        {"criterion": "device clearing time <= maximum disconnection time", "actual": tactual, "limit": tmax, "status": "PASS" if tactual <= tmax else "FAIL"},
    ]
    calculation = "FAIL" if any(item["status"] == "FAIL" for item in checks) else "PASS"
    evidence = normative_evidence if isinstance(normative_evidence, dict) else {}
    required = (
        "jurisdiction", "standard", "edition", "clause_or_table", "document", "page", "source_url",
        "loop_impedance_test_report", "device_model", "device_curve_reference", "reviewed_by_engineering",
        "reviewer_id", "review_date",
    )
    missing = [key for key in required if evidence.get(key) in (None, "")]
    if evidence.get("reviewed_by_engineering") is not True and "reviewed_by_engineering" not in missing:
        missing.append("reviewed_by_engineering")
    return {
        "calculation_status": calculation, "release_status": calculation if not missing else "HOLD",
        "prospective_fault_current_a": fault_current, "checks": checks, "missing_evidence": missing,
        "warning": "Only applicable to the declared TN fault-loop model; source/network impedance, device curve and test method must match the installed circuit.",
    }


def check_spd_voltage_coordination(
    *,
    maximum_continuous_system_voltage_v: float,
    spd_maximum_continuous_operating_voltage_v: float,
    spd_protection_level_up_v: float,
    equipment_impulse_withstand_voltage_uw_v: float,
    connection_lead_voltage_rise_v: float,
    normative_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Check supplied SPD Uc and effective Up against declared system/equipment ratings."""
    system_v = _positive("maximum_continuous_system_voltage_v", maximum_continuous_system_voltage_v)
    uc = _positive("spd_maximum_continuous_operating_voltage_v", spd_maximum_continuous_operating_voltage_v)
    up = _positive("spd_protection_level_up_v", spd_protection_level_up_v)
    uw = _positive("equipment_impulse_withstand_voltage_uw_v", equipment_impulse_withstand_voltage_uw_v)
    lead_rise = _finite("connection_lead_voltage_rise_v", connection_lead_voltage_rise_v)
    if lead_rise < 0:
        raise ProtectionCalculationError("connection_lead_voltage_rise_v cannot be negative")
    effective_up = up + lead_rise
    checks = [
        {"criterion": "SPD Uc >= maximum continuous system voltage", "actual": uc, "limit": system_v, "status": "PASS" if uc >= system_v else "FAIL"},
        {"criterion": "effective Up <= equipment Uw", "actual": effective_up, "limit": uw, "status": "PASS" if effective_up <= uw else "FAIL"},
    ]
    calculation = "FAIL" if any(item["status"] == "FAIL" for item in checks) else "PASS"
    evidence = normative_evidence if isinstance(normative_evidence, dict) else {}
    required = (
        "jurisdiction", "standard", "edition", "clause_or_table", "document", "page", "source_url",
        "spd_type", "system_earthing", "reviewed_by_engineering", "reviewer_id", "review_date",
    )
    missing = [key for key in required if evidence.get(key) in (None, "")]
    if evidence.get("reviewed_by_engineering") is not True and "reviewed_by_engineering" not in missing:
        missing.append("reviewed_by_engineering")
    return {
        "calculation_status": calculation, "release_status": calculation if not missing else "HOLD",
        "effective_protection_level_up_v": effective_up, "checks": checks, "missing_evidence": missing,
        "warning": "This screen does not establish lightning risk, SPD type/location, short-circuit withstand, backup protection, TOV capability, PV Ucpv suitability or complete OEM installation requirements.",
    }
