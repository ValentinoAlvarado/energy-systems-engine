from __future__ import annotations

import math


class BatteryEquationError(ValueError):
    """Invalid or physically inconsistent battery equation input."""


def _finite(**values: float) -> None:
    for name, value in values.items():
        if not math.isfinite(float(value)):
            raise BatteryEquationError(f"{name} must be finite")


def _positive(name: str, value: float) -> None:
    if float(value) <= 0:
        raise BatteryEquationError(f"{name} must be greater than zero")


def _positive_integer(name: str, value: int) -> None:
    if isinstance(value, bool) or int(value) != value or int(value) < 1:
        raise BatteryEquationError(f"{name} must be a positive integer")


def _fraction_from_percent(name: str, value: float) -> float:
    _finite(**{name: value})
    if not 0.0 <= float(value) <= 100.0:
        raise BatteryEquationError(f"{name} must be between 0 and 100 percent")
    return float(value) / 100.0


def battery_module_nominal_energy_kwh(
    nominal_voltage_v: float,
    capacity_ah: float,
) -> float:
    _finite(nominal_voltage_v=nominal_voltage_v, capacity_ah=capacity_ah)
    _positive("nominal_voltage_v", nominal_voltage_v)
    _positive("capacity_ah", capacity_ah)
    return float(nominal_voltage_v) * float(capacity_ah) / 1000.0


def battery_bank_nominal_energy_kwh(
    modules_series_count: int,
    strings_parallel_count: int,
    module_nominal_voltage_v: float,
    module_capacity_ah: float,
) -> float:
    """Nominal bank energy for identical modules in series/parallel."""
    _positive_integer("modules_series_count", modules_series_count)
    _positive_integer("strings_parallel_count", strings_parallel_count)
    _finite(
        module_nominal_voltage_v=module_nominal_voltage_v,
        module_capacity_ah=module_capacity_ah,
    )
    _positive("module_nominal_voltage_v", module_nominal_voltage_v)
    _positive("module_capacity_ah", module_capacity_ah)
    return (
        int(modules_series_count)
        * int(strings_parallel_count)
        * float(module_nominal_voltage_v)
        * float(module_capacity_ah)
        / 1000.0
    )


def battery_usable_energy_kwh(
    nominal_energy_kwh: float,
    depth_of_discharge_pct: float,
    state_of_health_pct: float,
) -> float:
    _finite(nominal_energy_kwh=nominal_energy_kwh)
    _positive("nominal_energy_kwh", nominal_energy_kwh)
    dod = _fraction_from_percent("depth_of_discharge_pct", depth_of_discharge_pct)
    soh = _fraction_from_percent("state_of_health_pct", state_of_health_pct)
    return float(nominal_energy_kwh) * dod * soh


def battery_autonomy_hours(
    usable_energy_kwh: float,
    inverter_efficiency_pct: float,
    ac_load_power_w: float,
) -> float:
    _finite(usable_energy_kwh=usable_energy_kwh)
    _positive("usable_energy_kwh", usable_energy_kwh)
    efficiency = _fraction_from_percent("inverter_efficiency_pct", inverter_efficiency_pct)
    if efficiency <= 0:
        raise BatteryEquationError("inverter_efficiency_pct must be greater than zero")
    _positive("ac_load_power_w", ac_load_power_w)
    return float(usable_energy_kwh) * 1000.0 * efficiency / float(ac_load_power_w)


def evaluate_battery_equation(equation_id: str, values: dict) -> dict:
    equations = {
        "EQ-BAT-001": (
            ("battery_voltage_nominal_v", "capacity_ah"),
            lambda x: battery_module_nominal_energy_kwh(
                x["battery_voltage_nominal_v"], x["capacity_ah"]
            ),
            "nominal_energy_kwh",
        ),
        "EQ-BAT-002": (
            ("nominal_energy_kwh", "depth_of_discharge_pct", "state_of_health_pct"),
            lambda x: battery_usable_energy_kwh(
                x["nominal_energy_kwh"], x["depth_of_discharge_pct"],
                x["state_of_health_pct"],
            ),
            "usable_energy_kwh",
        ),
        "EQ-BAT-003": (
            (
                "battery_modules_series_count",
                "battery_strings_parallel_count",
                "battery_voltage_nominal_v",
                "capacity_ah",
            ),
            lambda x: battery_bank_nominal_energy_kwh(
                x["battery_modules_series_count"],
                x["battery_strings_parallel_count"],
                x["battery_voltage_nominal_v"],
                x["capacity_ah"],
            ),
            "battery_bank_nominal_energy_kwh",
        ),
        "EQ-BAT-004": (
            ("usable_energy_kwh", "inverter_efficiency_pct", "ac_load_power_w"),
            lambda x: battery_autonomy_hours(
                x["usable_energy_kwh"],
                x["inverter_efficiency_pct"],
                x["ac_load_power_w"],
            ),
            "battery_autonomy_hours",
        ),
    }
    if equation_id not in equations:
        raise KeyError(f"Battery equation is not implemented: {equation_id}")
    required, function, output_id = equations[equation_id]
    missing = [key for key in required if key not in values or values[key] is None]
    if missing:
        return {
            "equation_id": equation_id,
            "status": "HOLD",
            "missing": missing,
            "output": output_id,
            "value": None,
        }
    return {
        "equation_id": equation_id,
        "status": "PASS",
        "missing": [],
        "output": output_id,
        "value": float(function(values)),
        "inputs": {key: values[key] for key in required},
    }
