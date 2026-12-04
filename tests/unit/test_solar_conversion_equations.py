import pytest

from energy_engine.physics.conversion.solar_converters import (
    ConversionEquationError,
    evaluate_bms_inverter_surge_coordination,
    evaluate_mppt_battery_charge_limit,
    inverter_dc_current_continuous_a,
    inverter_dc_current_surge_a,
    mppt_battery_charge_current_a,
)


def test_mppt_battery_charge_current_uses_efficiency_and_target_voltage():
    result = mppt_battery_charge_current_a(1650.0, 97.0, 14.4)
    assert result == pytest.approx(111.1458333333)


def test_mppt_charge_limit_checks_both_controller_and_battery_bms():
    result = evaluate_mppt_battery_charge_limit(80.0, 100.0, 70.0)
    assert result["status"] == "FAIL"
    assert [item["criterion"] for item in result["checks"] if item["status"] == "FAIL"] == [
        "battery_charge_current"
    ]


def test_mppt_charge_limit_holds_when_either_oem_limit_is_missing():
    result = evaluate_mppt_battery_charge_limit(80.0, 100.0, None)
    assert result["status"] == "HOLD"
    assert result["missing"] == ["battery_charge_current_max_a"]


def test_inverter_dc_current_continuous_uses_minimum_bus_voltage():
    assert inverter_dc_current_continuous_a(5000.0, 92.0, 46.0) == pytest.approx(
        5000.0 / (0.92 * 46.0)
    )


def test_inverter_dc_surge_current_requires_surge_efficiency():
    assert inverter_dc_current_surge_a(10000.0, 85.0, 46.0) == pytest.approx(
        10000.0 / (0.85 * 46.0)
    )
    with pytest.raises(ConversionEquationError):
        inverter_dc_current_surge_a(10000.0, 0.0, 46.0)


def test_inverter_bms_surge_coordination_checks_current_and_duration():
    result = evaluate_bms_inverter_surge_coordination(105.0, 5.0, 100.0, 3.0)
    assert result["status"] == "FAIL"
    assert [item["criterion"] for item in result["checks"] if item["status"] == "FAIL"] == [
        "surge_current", "surge_duration"
    ]


def test_inverter_bms_surge_coordination_holds_when_bms_duration_is_missing():
    result = evaluate_bms_inverter_surge_coordination(90.0, 2.0, 100.0, None)
    assert result["status"] == "HOLD"
    assert result["missing"] == ["bms_peak_duration_s"]
