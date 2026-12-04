import pytest

from energy_engine.physics.pv.solar_equations import (
    EquationInputError,
    evaluate_pv_equation,
    normalize_pv_temperature_coefficient,
    pv_array_isc,
    pv_dc_power_estimate,
    pv_design_current_from_isc,
    pv_mpp_power,
    pv_string_vmp_hot,
    pv_string_voc_cold,
)


def test_pv_mpp_equation_keeps_calculated_power_separate_from_oem_pmax():
    assert pv_mpp_power(18.5, 8.92) == pytest.approx(165.02)
    result = evaluate_pv_equation("EQ-PV-001", {"vmp_v": 18.5, "imp_a": 8.92})
    assert result["output"] == "maximum_power_calculated_w"


def test_string_cold_voc_uses_user_controlled_series_count():
    result = pv_string_voc_cold(10, 22.8, -0.003, -10.0)
    assert result == pytest.approx(251.94)


def test_array_isc_uses_user_controlled_parallel_string_count_and_hot_cell_temperature():
    result = pv_array_isc(3, 9.2, 0.0005, 70.0)
    assert result == pytest.approx(28.221)


def test_pv_array_power_multiplies_series_and_parallel_module_counts():
    result = pv_dc_power_estimate(2, 3, 165.0, 800.0, -0.004, 45.0, 0.9)
    assert result == pytest.approx(655.776)


def test_pv_power_loss_factor_cannot_be_assumed_outside_zero_to_one():
    with pytest.raises(EquationInputError):
        pv_dc_power_estimate(2, 3, 165.0, 800.0, -0.004, 45.0, 1.05)


def test_hot_string_vmp_requires_vmp_specific_temperature_coefficient():
    assert pv_string_vmp_hot(10, 18.5, -0.003, 65.0) == pytest.approx(162.8)


def test_relative_percentage_coefficient_is_normalised_to_per_kelvin():
    assert normalize_pv_temperature_coefficient(-0.4, "%/K") == pytest.approx(-0.004)


def test_absolute_vmp_coefficient_requires_and_uses_stc_reference():
    assert normalize_pv_temperature_coefficient(-0.12, "V/K", reference_value=18.5) == pytest.approx(-0.12 / 18.5)
    with pytest.raises(EquationInputError):
        normalize_pv_temperature_coefficient(-0.12, "V/K")


def test_unknown_coefficient_unit_is_rejected():
    with pytest.raises(EquationInputError):
        normalize_pv_temperature_coefficient(-0.4, "%/W")


def test_design_current_uses_supplied_standard_factor_without_hardcoded_multiplier():
    assert pv_design_current_from_isc(12.0, 1.1) == pytest.approx(13.2)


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


def test_equation_runner_executes_pv007_when_its_oem_coefficient_is_present():
    result = evaluate_pv_equation("EQ-PV-007", {
        "series_module_count": 10,
        "vmp_v": 18.5,
        "temperature_coefficient_vmp_per_k": -0.003,
        "maximum_cell_temperature_c": 65.0,
    })
    assert result["status"] == "PASS"
    assert result["value"] == pytest.approx(162.8)


def test_equation_runner_does_not_default_pv_normative_factor():
    result = evaluate_pv_equation("EQ-PV-008", {
        "array_isc_a": 12.0,
    })
    assert result["status"] == "HOLD"
    assert result["missing"] == ["pv_circuit_design_factor"]
