import pytest

from energy_engine.physics.pv.solar_equations import (
    EquationInputError,
    evaluate_pv_equation,
    pv_array_isc,
    pv_dc_power_estimate,
    pv_mpp_power,
    pv_string_voc_cold,
)


def test_pv_mpp_equation():
    assert pv_mpp_power(18.5, 8.92) == pytest.approx(165.02)


def test_string_cold_voc_uses_user_controlled_series_count():
    result = pv_string_voc_cold(10, 22.8, -0.003, -10.0)
    assert result == pytest.approx(251.94)


def test_array_isc_uses_user_controlled_parallel_string_count():
    result = pv_array_isc(3, 9.2, 0.0005, 70.0)
    assert result == pytest.approx(28.221)


def test_pv_power_estimate_requires_explicit_loss_factor():
    result = pv_dc_power_estimate(165.0, 800.0, -0.004, 45.0, 0.9)
    assert result == pytest.approx(109.296)


def test_pv_power_loss_factor_cannot_be_assumed_outside_zero_to_one():
    with pytest.raises(EquationInputError):
        pv_dc_power_estimate(165.0, 800.0, -0.004, 45.0, 1.05)


def test_equation_runner_holds_when_any_input_is_missing():
    result = evaluate_pv_equation("EQ-PV-004", {
        "series_module_count": 10,
        "voc_v": 22.8,
        "temperature_coefficient_voc_per_k": -0.003,
    })
    assert result["status"] == "HOLD"
    assert result["missing"] == ["design_cell_temperature_c"]


def test_equation_runner_executes_pv004_without_hidden_defaults():
    result = evaluate_pv_equation("EQ-PV-004", {
        "series_module_count": 10,
        "voc_v": 22.8,
        "temperature_coefficient_voc_per_k": -0.003,
        "design_cell_temperature_c": -10.0,
    })
    assert result["status"] == "PASS"
    assert result["output"] == "string_voc_cold_v"
    assert result["value"] == pytest.approx(251.94)
