import math

import pytest

from energy_engine.physics.conductors.voltage_drop import (
    ConductorCalculationError,
    calculate_ac_voltage_change,
    calculate_dc_voltage_drop,
    evaluate_conductor_equation,
    resistivity_at_temperature,
)


BASE = {
    "resistivity_ohm_m_at_reference": 1.724e-8,
    "temperature_coefficient_per_k": 0.00393,
    "reference_temperature_c": 20.0,
    "operating_temperature_c": 20.0,
    "length_one_way_m": 10.0,
    "cross_section_mm2": 2.5,
    "current_a": 10.0,
    "parallel_runs_per_pole": 1,
    "nominal_voltage_v": 12.0,
}


def test_resistivity_is_corrected_from_explicit_reference_temperature():
    rho = resistivity_at_temperature(
        1.724e-8,
        0.00393,
        20.0,
        70.0,
    )
    assert rho == pytest.approx(1.724e-8 * (1 + 0.00393 * 50))


def test_dc_voltage_drop_includes_line_and_return_and_reports_losses():
    report = calculate_dc_voltage_drop(**BASE)
    expected_resistance = 1.724e-8 * 20 / (2.5e-6)
    assert report["circuit_resistance_ohm"] == pytest.approx(expected_resistance)
    assert report["voltage_change_v"] == pytest.approx(10 * expected_resistance)
    assert report["resistive_losses_w"] == pytest.approx(100 * expected_resistance)
    assert report["voltage_change_pct"] == pytest.approx(
        10 * expected_resistance / 12 * 100
    )


def test_dc_parallel_runs_reduce_equivalent_resistance():
    one = calculate_dc_voltage_drop(**BASE)
    two = calculate_dc_voltage_drop(**{**BASE, "parallel_runs_per_pole": 2})
    assert two["circuit_resistance_ohm"] == pytest.approx(
        one["circuit_resistance_ohm"] / 2
    )
    assert two["voltage_change_v"] == pytest.approx(one["voltage_change_v"] / 2)
    assert two["resistive_losses_w"] == pytest.approx(one["resistive_losses_w"] / 2)


def test_dc_operating_temperature_changes_resistivity_and_drop():
    reference = calculate_dc_voltage_drop(**BASE)
    hot = calculate_dc_voltage_drop(**{**BASE, "operating_temperature_c": 70.0})
    assert hot["resistivity_at_operating_temperature_ohm_m"] > reference[
        "resistivity_at_operating_temperature_ohm_m"
    ]
    assert hot["voltage_change_v"] > reference["voltage_change_v"]


def test_single_phase_ac_voltage_change_includes_return_resistance_and_reactance():
    report = calculate_ac_voltage_change(
        system="SINGLE_PHASE",
        resistivity_ohm_m_at_reference=1.724e-8,
        temperature_coefficient_per_k=0.00393,
        reference_temperature_c=20.0,
        operating_temperature_c=20.0,
        length_one_way_m=10.0,
        cross_section_mm2=2.5,
        current_a=10.0,
        parallel_runs_per_phase=1,
        nominal_voltage_v=230.0,
        power_factor=0.8,
        power_factor_characteristic="LAGGING",
        reactance_ohm_per_km=0.2,
    )
    resistance_per_conductor_ohm_km = 1.724e-8 / 2.5e-6 * 1000
    expected = 10 * 0.01 * (
        2 * resistance_per_conductor_ohm_km * 0.8 + 0.2 * 0.6
    )
    assert report["voltage_change_v"] == pytest.approx(expected)
    assert report["resistive_losses_w"] == pytest.approx(
        10**2 * 2 * resistance_per_conductor_ohm_km * 0.01
    )


def test_leading_power_factor_reverses_reactive_term_without_reversing_resistance():
    common = {
        "system": "SINGLE_PHASE",
        "resistivity_ohm_m_at_reference": 1.724e-8,
        "temperature_coefficient_per_k": 0.00393,
        "reference_temperature_c": 20.0,
        "operating_temperature_c": 20.0,
        "length_one_way_m": 10.0,
        "cross_section_mm2": 2.5,
        "current_a": 10.0,
        "parallel_runs_per_phase": 1,
        "nominal_voltage_v": 230.0,
        "power_factor": 0.8,
        "reactance_ohm_per_km": 0.2,
    }
    lagging = calculate_ac_voltage_change(
        **common, power_factor_characteristic="LAGGING"
    )
    leading = calculate_ac_voltage_change(
        **common, power_factor_characteristic="LEADING"
    )
    assert lagging["voltage_change_v"] > leading["voltage_change_v"]
    assert lagging["resistive_losses_w"] == pytest.approx(
        leading["resistive_losses_w"]
    )


def test_balanced_three_phase_ac_uses_line_to_line_voltage_and_sqrt_three():
    report = calculate_ac_voltage_change(
        system="THREE_PHASE_BALANCED",
        resistivity_ohm_m_at_reference=1.724e-8,
        temperature_coefficient_per_k=0.00393,
        reference_temperature_c=20.0,
        operating_temperature_c=20.0,
        length_one_way_m=10.0,
        cross_section_mm2=2.5,
        current_a=10.0,
        parallel_runs_per_phase=1,
        nominal_voltage_v=400.0,
        power_factor=1.0,
        power_factor_characteristic="LAGGING",
        reactance_ohm_per_km=0.2,
    )
    r_phase_ohm_km = 1.724e-8 / 2.5e-6 * 1000
    expected = math.sqrt(3) * 10 * 0.01 * r_phase_ohm_km
    assert report["voltage_change_v"] == pytest.approx(expected)
    assert report["resistive_losses_w"] == pytest.approx(
        3 * 10**2 * r_phase_ohm_km * 0.01
    )
    assert report["voltage_change_pct"] == pytest.approx(expected / 400 * 100)


@pytest.mark.parametrize(
    "updates",
    [
        {"length_one_way_m": 0},
        {"cross_section_mm2": 0},
        {"current_a": -1},
        {"nominal_voltage_v": 0},
        {"parallel_runs_per_pole": 0},
        {"parallel_runs_per_pole": 1.5},
        {"resistivity_ohm_m_at_reference": 0},
    ],
)
def test_dc_rejects_invalid_geometry_and_material_values(updates):
    with pytest.raises((ConductorCalculationError, TypeError, ValueError)):
        calculate_dc_voltage_drop(**{**BASE, **updates})


def test_ac_rejects_unbalanced_topology_or_invalid_pf():
    with pytest.raises(ConductorCalculationError):
        calculate_ac_voltage_change(
            system="THREE_PHASE_UNBALANCED",
            resistivity_ohm_m_at_reference=1.724e-8,
            temperature_coefficient_per_k=0.00393,
            reference_temperature_c=20,
            operating_temperature_c=20,
            length_one_way_m=10,
            cross_section_mm2=2.5,
            current_a=10,
            parallel_runs_per_phase=1,
            nominal_voltage_v=400,
            power_factor=0.8,
            power_factor_characteristic="LAGGING",
            reactance_ohm_per_km=0.2,
        )


def test_equation_adapter_holds_when_required_material_or_design_data_is_missing():
    report = evaluate_conductor_equation(
        "EQ-CABLE-001",
        {
            "conductor_resistivity_ohm_m": 1.724e-8,
            "cable_length_m": 10,
        },
    )
    assert report["status"] == "HOLD"
    assert "conductor_temperature_coefficient_per_k" in report["missing"]
    assert report["value"] is None


def test_equation_adapter_exposes_calculated_dc_output():
    report = evaluate_conductor_equation(
        "EQ-CABLE-001",
        {
            "conductor_resistivity_ohm_m": 1.724e-8,
            "conductor_temperature_coefficient_per_k": 0.00393,
            "conductor_resistivity_reference_temperature_c": 20,
            "conductor_operating_temperature_c": 20,
            "cable_length_m": 10,
            "conductor_cross_section_mm2": 2.5,
            "design_current_a": 10,
            "parallel_conductor_runs_per_pole": 1,
            "circuit_nominal_voltage_v": 12,
        },
    )
    assert report["status"] == "PASS"
    assert report["output"] == "dc_voltage_drop_v"
    assert report["value"] == pytest.approx(1.3792)



def _verified_cable_material_attributes(include_reactance=True):
    attributes = [
        {
            "name": "conductor_resistivity_ohm_m",
            "value": 1.724e-8,
            "unit": "Ω·m",
            "condition": "Conductor material, 20 °C reference",
            "verification_status": "VERIFIED_FROM_SOURCE",
            "provenance": {"source": "cable-datasheet.pdf", "page_or_section": "Table 3"},
        },
        {
            "name": "conductor_temperature_coefficient_per_k",
            "value": 0.00393,
            "unit": "1/K",
            "condition": "Linear coefficient around 20 °C",
            "verification_status": "VERIFIED_FROM_SOURCE",
            "provenance": {"source": "cable-datasheet.pdf", "page_or_section": "Table 3"},
        },
        {
            "name": "conductor_resistivity_reference_temperature_c",
            "value": 20,
            "unit": "°C",
            "condition": "Reference for declared resistivity",
            "verification_status": "VERIFIED_FROM_SOURCE",
            "provenance": {"source": "cable-datasheet.pdf", "page_or_section": "Table 3"},
        },
    ]
    if include_reactance:
        attributes.append(
            {
                "name": "reactance_ohm_per_km",
                "value": 0.2,
                "unit": "Ω/km",
                "condition": "Single-phase loop effective value for stated cable arrangement",
                "verification_status": "VERIFIED_FROM_SOURCE",
                "provenance": {"source": "cable-datasheet.pdf", "page_or_section": "Table 5"},
            }
        )
    return attributes


def test_resolver_and_adapter_execute_dc_drop_only_with_verified_material_data():
    from energy_engine.physics.pv.variable_catalog import resolve_equation_inputs

    design = {
        "cable_length_m": 10,
        "conductor_cross_section_mm2": 2.5,
        "parallel_conductor_runs_per_pole": 1,
        "design_current_a": 10,
        "circuit_nominal_voltage_v": 12,
        "conductor_operating_temperature_c": 20,
    }
    resolved = resolve_equation_inputs(
        "EQ-CABLE-001",
        design_inputs=design,
        component_attributes=_verified_cable_material_attributes(),
    )
    assert resolved["status"] == "READY"
    values = {name: item["value"] for name, item in resolved["inputs"].items()}
    report = evaluate_conductor_equation("EQ-CABLE-001", values)
    assert report["status"] == "PASS"
    assert report["value"] == pytest.approx(1.3792)


def test_single_phase_ac_requires_reactance_with_geometry_provenance():
    from energy_engine.physics.pv.variable_catalog import resolve_equation_inputs

    design = {
        "cable_length_m": 10,
        "conductor_cross_section_mm2": 2.5,
        "parallel_conductor_runs_per_pole": 1,
        "design_current_a": 10,
        "circuit_nominal_voltage_v": 230,
        "conductor_operating_temperature_c": 20,
        "power_factor": 0.8,
        "power_factor_characteristic": "LAGGING",
    }
    unresolved = resolve_equation_inputs(
        "EQ-CABLE-005",
        design_inputs=design,
        component_attributes=_verified_cable_material_attributes(include_reactance=False),
    )
    assert unresolved["status"] == "HOLD"
    assert "reactance_ohm_per_km" in unresolved["missing"]

    resolved = resolve_equation_inputs(
        "EQ-CABLE-005",
        design_inputs=design,
        component_attributes=_verified_cable_material_attributes(include_reactance=True),
    )
    assert resolved["status"] == "READY"
    values = {name: item["value"] for name, item in resolved["inputs"].items()}
    report = evaluate_conductor_equation("EQ-CABLE-005", values)
    assert report["status"] == "PASS"
    assert report["output"] == "ac_single_phase_voltage_change_v"


def test_three_phase_adapter_uses_balanced_three_phase_model():
    values = {
        "conductor_resistivity_ohm_m": 1.724e-8,
        "conductor_temperature_coefficient_per_k": 0.00393,
        "conductor_resistivity_reference_temperature_c": 20,
        "conductor_operating_temperature_c": 20,
        "cable_length_m": 10,
        "conductor_cross_section_mm2": 2.5,
        "design_current_a": 10,
        "parallel_conductor_runs_per_pole": 1,
        "circuit_nominal_voltage_v": 400,
        "power_factor": 1,
        "power_factor_characteristic": "LAGGING",
        "reactance_ohm_per_km": 0.2,
    }
    report = evaluate_conductor_equation("EQ-CABLE-006", values)
    assert report["status"] == "PASS"
    assert report["output"] == "ac_three_phase_voltage_change_v"
    assert report["details"]["system"] == "THREE_PHASE_BALANCED"


def test_unverified_or_wrong_unit_cable_material_does_not_resolve():
    from energy_engine.physics.pv.variable_catalog import resolve_equation_inputs

    design = {
        "cable_length_m": 10,
        "conductor_cross_section_mm2": 2.5,
        "parallel_conductor_runs_per_pole": 1,
        "design_current_a": 10,
        "circuit_nominal_voltage_v": 12,
        "conductor_operating_temperature_c": 20,
    }
    attributes = _verified_cable_material_attributes()
    attributes[0]["unit"] = "mΩ·m"
    attributes[0]["verification_status"] = "UNVERIFIED_CANDIDATE"
    report = resolve_equation_inputs(
        "EQ-CABLE-001",
        design_inputs=design,
        component_attributes=attributes,
    )
    assert report["status"] == "HOLD"
    assert "conductor_resistivity_ohm_m" in report["unverified"]



def test_conductor_streamlit_view_module_imports():
    from apps.web.views.conductor_design import render_conductor_design_page

    assert callable(render_conductor_design_page)
