import pytest

from energy_engine.physics.storage.battery_equations import (
    BatteryEquationError,
    battery_autonomy_hours,
    battery_bank_nominal_energy_kwh,
    battery_usable_energy_kwh,
    evaluate_battery_equation,
)


def test_battery_bank_energy_uses_explicit_series_and_parallel_counts():
    result = battery_bank_nominal_energy_kwh(2, 2, 12.8, 100.0)
    assert result == pytest.approx(5.12)


def test_battery_usable_energy_converts_percentages_to_fractions():
    assert battery_usable_energy_kwh(5.12, 80.0, 95.0) == pytest.approx(3.8912)


def test_battery_autonomy_uses_load_and_inverter_efficiency():
    assert battery_autonomy_hours(3.8912, 90.0, 500.0) == pytest.approx(7.00416)


def test_battery_equation_holds_when_series_parallel_counts_missing():
    result = evaluate_battery_equation("EQ-BAT-003", {
        "battery_voltage_nominal_v": 12.8,
        "capacity_ah": 100.0,
        "battery_modules_series_count": 2,
    })
    assert result["status"] == "HOLD"
    assert result["missing"] == ["battery_strings_parallel_count"]


def test_battery_bank_rejects_nonpositive_module_counts():
    with pytest.raises(BatteryEquationError):
        battery_bank_nominal_energy_kwh(0, 2, 12.8, 100.0)


def test_battery_module_energy_equation():
    result = evaluate_battery_equation("EQ-BAT-001", {
        "battery_voltage_nominal_v": 12.8,
        "capacity_ah": 100.0,
    })
    assert result["status"] == "PASS"
    assert result["value"] == pytest.approx(1.28)


def test_battery_usable_energy_equation_runs_with_verified_percent_inputs():
    result = evaluate_battery_equation("EQ-BAT-002", {
        "nominal_energy_kwh": 1.28,
        "depth_of_discharge_pct": 80.0,
        "state_of_health_pct": 95.0,
    })
    assert result["status"] == "PASS"
    assert result["value"] == pytest.approx(0.9728)
