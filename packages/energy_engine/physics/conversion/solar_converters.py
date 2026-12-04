from __future__ import annotations

import math


class ConversionEquationError(ValueError):
    """Invalid or physically inconsistent converter equation input."""


def _finite(**values: float) -> None:
    for name, value in values.items():
        if not math.isfinite(float(value)):
            raise ConversionEquationError(f"{name} must be finite")


def _positive(name: str, value: float) -> None:
    if float(value) <= 0:
        raise ConversionEquationError(f"{name} must be greater than zero")


def _efficiency_fraction(name: str, value: float) -> float:
    _finite(**{name: value})
    if not 0.0 < float(value) <= 100.0:
        raise ConversionEquationError(f"{name} must be greater than zero and at most 100 percent")
    return float(value) / 100.0


def mppt_battery_charge_current_a(
    pv_dc_power_w: float,
    mppt_efficiency_pct: float,
    battery_charge_voltage_target_v: float,
) -> float:
    _finite(pv_dc_power_w=pv_dc_power_w)
    if pv_dc_power_w < 0:
        raise ConversionEquationError("pv_dc_power_w cannot be negative")
    efficiency = _efficiency_fraction("mppt_efficiency_pct", mppt_efficiency_pct)
    _positive("battery_charge_voltage_target_v", battery_charge_voltage_target_v)
    return float(pv_dc_power_w) * efficiency / float(battery_charge_voltage_target_v)


def inverter_dc_current_continuous_a(
    inverter_continuous_power_w: float,
    inverter_efficiency_pct: float,
    dc_bus_min_voltage_v: float,
) -> float:
    _finite(inverter_continuous_power_w=inverter_continuous_power_w)
    _positive("inverter_continuous_power_w", inverter_continuous_power_w)
    efficiency = _efficiency_fraction("inverter_efficiency_pct", inverter_efficiency_pct)
    _positive("dc_bus_min_voltage_v", dc_bus_min_voltage_v)
    return float(inverter_continuous_power_w) / (
        efficiency * float(dc_bus_min_voltage_v)
    )


def inverter_dc_current_surge_a(
    inverter_surge_power_w: float,
    inverter_surge_efficiency_pct: float,
    dc_bus_min_voltage_v: float,
) -> float:
    _finite(inverter_surge_power_w=inverter_surge_power_w)
    _positive("inverter_surge_power_w", inverter_surge_power_w)
    efficiency = _efficiency_fraction(
        "inverter_surge_efficiency_pct", inverter_surge_efficiency_pct
    )
    _positive("dc_bus_min_voltage_v", dc_bus_min_voltage_v)
    return float(inverter_surge_power_w) / (
        efficiency * float(dc_bus_min_voltage_v)
    )


def evaluate_bms_inverter_surge_coordination(
    inverter_surge_current_a: float | None,
    inverter_surge_duration_s: float | None,
    bms_peak_discharge_current_a: float | None,
    bms_peak_duration_s: float | None,
) -> dict:
    """Compare current AND duration. Missing/ambiguous OEM values stay HOLD."""
    values = {
        "inverter_surge_current_a": inverter_surge_current_a,
        "inverter_surge_duration_s": inverter_surge_duration_s,
        "bms_peak_discharge_current_a": bms_peak_discharge_current_a,
        "bms_peak_duration_s": bms_peak_duration_s,
    }
    missing = [name for name, value in values.items() if value is None]
    if missing:
        return {"status": "HOLD", "missing": missing, "checks": []}
    _finite(**values)
    for name in ("inverter_surge_current_a", "inverter_surge_duration_s",
                 "bms_peak_discharge_current_a", "bms_peak_duration_s"):
        _positive(name, values[name])
    checks = [
        {
            "criterion": "surge_current",
            "actual": float(inverter_surge_current_a),
            "limit": float(bms_peak_discharge_current_a),
            "status": "PASS" if inverter_surge_current_a <= bms_peak_discharge_current_a else "FAIL",
        },
        {
            "criterion": "surge_duration",
            "actual": float(inverter_surge_duration_s),
            "limit": float(bms_peak_duration_s),
            "status": "PASS" if inverter_surge_duration_s <= bms_peak_duration_s else "FAIL",
        },
    ]
    return {
        "status": "FAIL" if any(check["status"] == "FAIL" for check in checks) else "PASS",
        "missing": [],
        "checks": checks,
    }


def evaluate_mppt_battery_charge_limit(
    charge_current_a: float | None,
    mppt_charge_current_max_a: float | None,
    battery_charge_current_max_a: float | None,
) -> dict:
    values = {
        "charge_current_a": charge_current_a,
        "mppt_charge_current_max_a": mppt_charge_current_max_a,
        "battery_charge_current_max_a": battery_charge_current_max_a,
    }
    missing = [name for name, value in values.items() if value is None]
    if missing:
        return {"status": "HOLD", "missing": missing, "checks": []}
    _finite(**values)
    for name, value in values.items():
        _positive(name, value)
    checks = [
        {
            "criterion": "mppt_charge_current",
            "actual": charge_current_a,
            "limit": mppt_charge_current_max_a,
            "status": "PASS" if charge_current_a <= mppt_charge_current_max_a else "FAIL",
        },
        {
            "criterion": "battery_charge_current",
            "actual": charge_current_a,
            "limit": battery_charge_current_max_a,
            "status": "PASS" if charge_current_a <= battery_charge_current_max_a else "FAIL",
        },
    ]
    return {
        "status": "FAIL" if any(check["status"] == "FAIL" for check in checks) else "PASS",
        "missing": [],
        "checks": checks,
    }
