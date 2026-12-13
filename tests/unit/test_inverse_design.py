from __future__ import annotations

import pytest

from energy_engine.selection.inverse_design import (
    get_equation_inventory,
    get_model_inventory,
    merge_design_inputs,
    run_inverse_design,
    solve_inverse_equation,
)


def _verified(value, unit=None):
    return {
        "value": value,
        "unit": unit,
        "verification_status": "VERIFIED_FROM_SOURCE",
        "provenance": {"source": "fixture.pdf", "source_location": "p. 1, table 1"},
    }


def test_inverse_registry_covers_all_declared_formula_entries():
    formulas = get_equation_inventory()
    assert len(formulas) == 28
    assert {item["id"] for item in formulas} >= {
        "EQ-PV-001", "EQ-PV-008", "EQ-BAT-004", "EQ-INV-003", "EQ-CABLE-006"
    }


def test_physical_model_catalog_exposes_all_six_domains():
    domains = get_model_inventory()
    assert len(domains) == 6
    assert sum(len(domain.get("equations", [])) for domain in domains) == 33


def test_inverse_pv_mpp_solves_for_vmp_and_marks_inferred_candidate():
    result = solve_inverse_equation(
        "EQ-PV-001",
        {"maximum_power_calculated_w": 165, "imp_a": _verified(9.17)},
        "vmp_v",
    )
    assert result["status"] == "CANDIDATE"
    assert result["value"] == pytest.approx(165 / 9.17)
    assert result["value_record"]["verification_status"] == "INFERRED"


def test_inverse_pv_string_voltage_solves_module_count_as_non_integer_candidate():
    result = solve_inverse_equation(
        "EQ-PV-004",
        {
            "string_voc_cold_v": _verified(80),
            "voc_v": _verified(22.0),
            "temperature_coefficient_voc_per_k": _verified(-0.003),
            "design_cell_temperature_c": _verified(-5),
        },
        "series_module_count",
    )
    assert result["status"] == "CANDIDATE"
    assert result["discrete_variable"] is True
    assert result["integer_candidate_ceiling"] >= 1


def test_inverse_normative_equation_stays_on_hold_without_complete_provenance():
    result = solve_inverse_equation(
        "EQ-PV-008",
        {
            "pv_design_current_a": _verified(12),
            "array_isc_a": _verified(10),
            "pv_circuit_design_factor": {
                "value": 1.25,
                "verification_status": "USER_DECLARED",
            },
        },
        "array_isc_a",
    )
    assert result["status"] == "HOLD"


def test_forward_propagation_keeps_calculated_outputs_separate_from_oem_data():
    result = run_inverse_design({
        "vmp_v": _verified(18.0, "V"),
        "imp_a": _verified(9.0, "A"),
    })
    assert result["values"]["maximum_power_calculated_w"]["value"] == pytest.approx(162.0)
    assert result["values"]["maximum_power_calculated_w"]["verification_status"] == "CALCULATED_FROM_VERIFIED_INPUTS"


def test_categorical_inputs_are_preserved_for_inverse_conductor_equations():
    result = solve_inverse_equation(
        "EQ-CABLE-005",
        {
            "ac_single_phase_voltage_change_v": _verified(2.0),
            "conductor_resistivity_ohm_m": _verified(1.724e-8),
            "conductor_temperature_coefficient_per_k": _verified(0.00393),
            "conductor_resistivity_reference_temperature_c": _verified(20.0),
            "conductor_operating_temperature_c": _verified(20.0),
            "cable_length_m": _verified(10.0),
            "circuit_nominal_voltage_v": _verified(230.0),
            "design_current_a": _verified(10.0),
            "parallel_conductor_runs_per_pole": _verified(1),
            "power_factor": _verified(0.8),
            "power_factor_characteristic": {"value": "LAGGING", "verification_status": "USER_DECLARED"},
            "reactance_ohm_per_km": _verified(0.2),
        },
        "conductor_cross_section_mm2",
    )
    assert result["status"] == "CANDIDATE"
    assert result["value"] > 0



def test_manual_value_does_not_silently_override_selected_component_conflict():
    components = {
        "vmp_v": {
            "value": 18.0,
            "unit": "V",
            "verification_status": "UNVERIFIED_CANDIDATE",
            "component": "PV selected",
        }
    }
    manual = {
        "vmp_v": {
            "value": 20.0,
            "unit": "V",
            "verification_status": "USER_DECLARED",
            "record_type": "known_input",
        }
    }
    merged, conflicts = merge_design_inputs(components, manual)
    assert len(conflicts) == 1
    assert merged["vmp_v"]["value"] is None
    assert merged["vmp_v"]["verification_status"] == "CONFLICT"


def test_identical_component_and_manual_values_preserve_both_sources_and_strongest_status():
    components = {
        "vmp_v": {
            "value": 18.0,
            "unit": "V",
            "verification_status": "UNVERIFIED_CANDIDATE",
            "provenance": {"source": "catalog.pdf"},
            "component": "PV selected",
        }
    }
    manual = {
        "vmp_v": {
            "value": 18.0 + 1e-12,
            "unit": "V",
            "verification_status": "VERIFIED_FROM_SOURCE",
            "provenance": {"source": "oem-datasheet.pdf", "source_location": "page 2"},
            "record_type": "known_input",
        }
    }
    merged, conflicts = merge_design_inputs(components, manual)
    assert conflicts == []
    assert merged["vmp_v"]["verification_status"] == "VERIFIED_FROM_SOURCE"
    assert len(merged["vmp_v"]["alternate_sources"]) == 2


def test_same_numeric_value_with_different_units_is_not_merged_without_conversion():
    components = {
        "rated_power_w": {
            "value": 500.0,
            "unit": "W",
            "verification_status": "VERIFIED_FROM_SOURCE",
        }
    }
    manual = {
        "rated_power_w": {
            "value": 500.0,
            "unit": "kW",
            "verification_status": "USER_DECLARED",
        }
    }
    merged, conflicts = merge_design_inputs(components, manual)
    assert len(conflicts) == 1
    assert merged["rated_power_w"]["value"] is None



def test_inverse_discrete_count_is_not_propagated_without_explicit_integer_choice():
    known = {
        "string_voc_cold_v": _verified(95.92, "V"),
        "voc_v": _verified(22.0, "V"),
        "temperature_coefficient_voc_per_k": _verified(-0.003, "1/K"),
        "design_cell_temperature_c": _verified(-5.0, "°C"),
    }
    result = run_inverse_design(known)
    equation = next(
        item for item in result["equations"]
        if item.get("equation_id") == "EQ-PV-004"
    )
    assert result["status"] == "INCOMPLETE_DISCRETE_DECISIONS"
    assert result["pending_discrete_choices"] == ["EQ-PV-004"]
    assert equation["needs_discrete_choice"] is True
    assert equation["integer_candidates"] == [4]
    assert "series_module_count" not in result["values"]
    assert "series_module_count" not in result["calculated_variables"]


def test_inverse_discrete_count_propagates_only_after_explicit_integer_choice():
    known = {
        "string_voc_cold_v": _verified(95.92, "V"),
        "voc_v": _verified(22.0, "V"),
        "temperature_coefficient_voc_per_k": _verified(-0.003, "1/K"),
        "design_cell_temperature_c": _verified(-5.0, "°C"),
    }
    result = run_inverse_design(
        known,
        discrete_choices={"EQ-PV-004": 4},
    )
    record = result["values"]["series_module_count"]
    assert record["value"] == 4
    assert record["verification_status"] == "INFERRED_DISCRETE_CANDIDATE"
    assert record["provenance"]["selected_integer_candidate"] == 4


def test_inverse_discrete_count_rejects_an_integer_not_in_calculated_alternatives():
    known = {
        "string_voc_cold_v": _verified(95.92, "V"),
        "voc_v": _verified(22.0, "V"),
        "temperature_coefficient_voc_per_k": _verified(-0.003, "1/K"),
        "design_cell_temperature_c": _verified(-5.0, "°C"),
    }
    result = run_inverse_design(
        known,
        discrete_choices={"EQ-PV-004": 6},
    )
    equation = next(
        item for item in result["equations"]
        if item.get("equation_id") == "EQ-PV-004"
    )
    assert equation["status"] == "HOLD"
    assert "series_module_count" not in result["values"]



def test_inverse_discrete_count_rejects_fractional_user_choice():
    known = {
        "string_voc_cold_v": _verified(95.92, "V"),
        "voc_v": _verified(22.0, "V"),
        "temperature_coefficient_voc_per_k": _verified(-0.003, "1/K"),
        "design_cell_temperature_c": _verified(-5.0, "°C"),
    }
    result = run_inverse_design(
        known,
        discrete_choices={"EQ-PV-004": 4.5},
    )
    equation = next(
        item for item in result["equations"]
        if item.get("equation_id") == "EQ-PV-004"
    )
    assert equation["status"] == "HOLD"
    assert "series_module_count" not in result["values"]
