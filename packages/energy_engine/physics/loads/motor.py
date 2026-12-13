from __future__ import annotations

import math
from typing import Any


class MotorLoadError(ValueError):
    """Invalid motor electrical data or starting duty."""


def _finite(name: str, value: Any) -> float:
    if isinstance(value, bool):
        raise MotorLoadError(f"{name} must be finite")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise MotorLoadError(f"{name} must be finite") from exc
    if not math.isfinite(number):
        raise MotorLoadError(f"{name} must be finite")
    return number


def motor_input_power_w(mechanical_output_power_w: float, efficiency_pct: float) -> float:
    """Convert shaft output power into electrical active input power."""
    output = _finite("mechanical_output_power_w", mechanical_output_power_w)
    efficiency = _finite("efficiency_pct", efficiency_pct)
    if output <= 0 or not 0 < efficiency <= 100:
        raise MotorLoadError("Motor power must be positive and efficiency must be in (0, 100]")
    return output / (efficiency / 100.0)


def motor_rated_line_current_a(
    *,
    mechanical_output_power_w: float,
    efficiency_pct: float,
    power_factor: float,
    line_voltage_v: float,
    phase_count: int,
) -> dict[str, float]:
    """Calculate balanced 1φ/3φ motor input current from mechanical kW data."""
    power = motor_input_power_w(mechanical_output_power_w, efficiency_pct)
    pf = _finite("power_factor", power_factor)
    voltage = _finite("line_voltage_v", line_voltage_v)
    if not 0 < pf <= 1 or voltage <= 0:
        raise MotorLoadError("Power factor must be in (0, 1] and voltage positive")
    if isinstance(phase_count, bool) or phase_count not in {1, 3}:
        raise MotorLoadError("phase_count must be 1 or 3; unbalanced/multiphase systems require another model")
    apparent_power_va = power / pf
    denominator = voltage * pf if phase_count == 1 else math.sqrt(3.0) * voltage * pf
    return {
        "motor_input_active_power_w": power,
        "motor_input_apparent_power_va": apparent_power_va,
        "rated_line_current_a": power / denominator,
        "phase_count": float(phase_count),
        "line_voltage_v": voltage,
        "power_factor": pf,
    }


def evaluate_motor_start_event(
    *,
    measured_or_oem_starting_current_a: float | None,
    starting_duration_s: float | None,
    supply_voltage_v: float,
    phase_count: int,
    inverter_surge_current_limit_a: float | None,
    inverter_surge_duration_limit_s: float | None,
    motor_start_power_factor: float | None,
    evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Screen a motor start against an inverter transient-current envelope.

    Starting current and duration must be measured or taken from the exact motor
    and starter OEM documentation. The function deliberately has no locked-rotor
    multiplier default.
    """
    voltage = _finite("supply_voltage_v", supply_voltage_v)
    if voltage <= 0:
        raise MotorLoadError("supply_voltage_v must be positive")
    if isinstance(phase_count, bool) or phase_count not in {1, 3}:
        raise MotorLoadError("phase_count must be 1 or 3")
    required = {
        "measured_or_oem_starting_current_a": measured_or_oem_starting_current_a,
        "starting_duration_s": starting_duration_s,
        "inverter_surge_current_limit_a": inverter_surge_current_limit_a,
        "inverter_surge_duration_limit_s": inverter_surge_duration_limit_s,
        "motor_start_power_factor": motor_start_power_factor,
    }
    missing = [name for name, value in required.items() if value is None]
    if missing:
        return {"calculation_status": "HOLD", "release_status": "HOLD", "missing": missing, "checks": []}
    current = _finite("measured_or_oem_starting_current_a", measured_or_oem_starting_current_a)
    duration = _finite("starting_duration_s", starting_duration_s)
    current_limit = _finite("inverter_surge_current_limit_a", inverter_surge_current_limit_a)
    duration_limit = _finite("inverter_surge_duration_limit_s", inverter_surge_duration_limit_s)
    pf = _finite("motor_start_power_factor", motor_start_power_factor)
    if min(current, duration, current_limit, duration_limit) <= 0 or not 0 < pf <= 1:
        raise MotorLoadError("Starting currents/duration must be positive and start power factor in (0, 1]")
    apparent = (voltage * current) if phase_count == 1 else (math.sqrt(3.0) * voltage * current)
    active = apparent * pf
    checks = [
        {"criterion": "starting current <= inverter transient current limit", "actual": current, "limit": current_limit, "status": "PASS" if current <= current_limit else "FAIL"},
        {"criterion": "starting duration <= inverter transient duration", "actual": duration, "limit": duration_limit, "status": "PASS" if duration <= duration_limit else "FAIL"},
    ]
    source = evidence if isinstance(evidence, dict) else {}
    required_evidence = ("motor_document", "motor_revision", "starter_document", "inverter_document", "inverter_revision", "source_url", "reviewed_by_engineering", "reviewer_id", "review_date")
    evidence_missing = [key for key in required_evidence if source.get(key) in (None, "")]
    if source.get("reviewed_by_engineering") is not True:
        evidence_missing.append("reviewed_by_engineering")
    numeric = "FAIL" if any(item["status"] == "FAIL" for item in checks) else "PASS"
    release = numeric if not evidence_missing else "HOLD"
    return {
        "calculation_status": numeric,
        "release_status": release,
        "starting_current_a": current,
        "starting_duration_s": duration,
        "starting_apparent_power_va": apparent,
        "starting_active_power_w": active,
        "checks": checks,
        "missing_evidence": evidence_missing,
        "warning": "Starting voltage dip, torque acceleration, thermal withstand and repeated start duty require motor/starter and inverter dynamic curves.",
    }
