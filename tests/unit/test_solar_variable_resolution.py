import pytest

from energy_engine.physics.pv.variable_catalog import (
    filter_datasheet_candidates,
    resolve_equation_inputs,
    validate_solar_variable_catalog,
)


def test_all_solar_formula_inputs_have_source_policies():
    assert validate_solar_variable_catalog() == []
    from energy_engine.physics.pv.variable_catalog import get_solar_variables

    assert not any(item["id"].startswith("forecast_") for item in get_solar_variables())


def test_series_and_parallel_counts_are_project_choices_not_datasheet_values():
    candidates = [
        {"attribute_id": "series_module_count", "value": 12},
        {"attribute_id": "parallel_string_count", "value": 3},
        {"attribute_id": "voc_v", "value": 22.8},
        {"attribute_id": "isc_a", "value": 9.2},
    ]
    filtered = filter_datasheet_candidates(candidates)
    assert {item["attribute_id"] for item in filtered} == {"voc_v", "isc_a"}


def test_pdf_datasheet_candidates_are_filtered_to_equation_inputs():
    candidates = [
        {"attribute_id": "voc_v", "value": 22.8},
        {"attribute_id": "module_efficiency_pct", "value": 19.0},
        {"attribute_id": "random_unmapped_value", "value": 42},
    ]
    filtered = filter_datasheet_candidates(candidates, component_type_id="pv_module")
    assert [item["attribute_id"] for item in filtered] == ["voc_v"]
    assert filtered[0]["candidate_usage"] == "REQUIRES_EXPLICIT_SOURCE"


def test_equation_input_resolver_uses_project_values_for_string_design():
    report = resolve_equation_inputs(
        "EQ-PV-004",
        design_inputs={"series_module_count": 10, "design_cell_temperature_c": -10.0},
        component_attributes=[
            {
                "name": "voc_v",
                "value": 22.8,
                "unit": "V",
                "verification_status": "VERIFIED_FROM_SOURCE",
                "provenance": {"file": "module.pdf", "page": 2},
            },
            {
                "name": "temperature_coefficient_voc_per_k",
                "value": -0.003,
                "unit": "1/K",
                "verification_status": "VERIFIED_FROM_SOURCE",
                "provenance": {"file": "module.pdf", "page": 2},
            },
        ],
    )
    assert report["status"] == "READY"
    assert report["inputs"]["series_module_count"]["source_role"] == "project_design_choice"
    assert report["inputs"]["series_module_count"]["value"] == 10
    assert report["inputs"]["voc_v"]["source_role"] == "datasheet_parameter"


def test_unverified_datasheet_parameter_keeps_equation_on_hold():
    report = resolve_equation_inputs(
        "EQ-PV-004",
        design_inputs={"series_module_count": 10, "design_cell_temperature_c": -10.0},
        component_attributes=[
            {"name": "voc_v", "value": 22.8, "unit": "V",
             "verification_status": "UNVERIFIED_CANDIDATE"},
            {"name": "temperature_coefficient_voc_per_k", "value": -0.003, "unit": "1/K",
             "verification_status": "VERIFIED_FROM_SOURCE"},
        ],
    )
    assert report["status"] == "HOLD"
    assert report["unverified"] == ["voc_v"]


def test_design_depth_of_discharge_is_checked_against_verified_oem_ceiling():
    base = {
        "design_inputs": {"depth_of_discharge_pct": 80},
        "component_attributes": [{
            "name": "depth_of_discharge_max_pct", "value": 90, "unit": "%",
            "verification_status": "VERIFIED_FROM_SOURCE",
        }],
    }
    valid = resolve_equation_inputs("EQ-BAT-002", **base,
        derived_values={"nominal_energy_kwh": 1.28},
        measurements={"state_of_health_pct": 100},
    )
    assert valid["status"] == "READY"
    assert valid["inputs"]["depth_of_discharge_pct"]["value"] == 80

    invalid = resolve_equation_inputs("EQ-BAT-002",
        design_inputs={"depth_of_discharge_pct": 95},
        component_attributes=base["component_attributes"],
        derived_values={"nominal_energy_kwh": 1.28},
        measurements={"state_of_health_pct": 100},
    )
    assert invalid["status"] == "FAIL"
    assert invalid["failed"] == ["depth_of_discharge_pct"]


def test_charge_voltage_target_is_bounded_by_battery_and_mppt_oem_limits():
    attributes = [
        {"name": "mppt_efficiency_pct", "value": 98, "unit": "%",
         "verification_status": "VERIFIED_FROM_SOURCE"},
        {"name": "battery_charge_voltage_max_v", "value": 14.6, "unit": "V",
         "verification_status": "VERIFIED_FROM_SOURCE"},
        {"name": "mppt_battery_voltage_max_v", "value": 15.0, "unit": "V",
         "verification_status": "VERIFIED_FROM_SOURCE"},
    ]
    valid = resolve_equation_inputs(
        "EQ-MPPT-001",
        design_inputs={"battery_charge_voltage_target_v": 14.4},
        component_attributes=attributes,
        derived_values={"pv_dc_power_estimate_w": {"value": 120, "unit": "W"}},
    )
    assert valid["status"] == "READY"
    assert valid["inputs"]["battery_charge_voltage_target_v"]["oem_limit"] == 14.6

    outside_battery_window = resolve_equation_inputs(
        "EQ-MPPT-001",
        design_inputs={"battery_charge_voltage_target_v": 14.8},
        component_attributes=attributes,
        derived_values={"pv_dc_power_estimate_w": {"value": 120, "unit": "W"}},
    )
    assert outside_battery_window["status"] == "FAIL"
    assert outside_battery_window["failed"] == ["battery_charge_voltage_target_v"]

    missing_mppt_limit = resolve_equation_inputs(
        "EQ-MPPT-001",
        design_inputs={"battery_charge_voltage_target_v": 14.4},
        component_attributes=attributes[:2],
        derived_values={"pv_dc_power_estimate_w": {"value": 120, "unit": "W"}},
    )
    assert missing_mppt_limit["status"] == "HOLD"
    assert "mppt_battery_voltage_max_v" in missing_mppt_limit["missing"]


def test_non_numeric_verified_oem_ceiling_stays_on_hold():
    report = resolve_equation_inputs(
        "EQ-BAT-002",
        design_inputs={"depth_of_discharge_pct": 80},
        component_attributes=[{
            "name": "depth_of_discharge_max_pct",
            "value": "consult manual",
            "unit": "%",
            "verification_status": "VERIFIED_FROM_SOURCE",
        }],
        derived_values={"nominal_energy_kwh": 1.28},
        measurements={"state_of_health_pct": 95},
    )
    assert report["status"] == "HOLD"
    assert "depth_of_discharge_max_pct" in report["unverified"]


def test_conductor_section_requires_user_selection_even_when_datasheet_candidate_exists():
    report = resolve_equation_inputs(
        "EQ-CABLE-001",
        design_inputs={"cable_length_m": 5.0, "conductor_cross_section_mm2": 6.0,
                       "design_current_a": 12.0},
        component_attributes=[
            {
                "name": "conductor_cross_section_mm2", "value": 10.0, "unit": "mm²",
                "verification_status": "VERIFIED_FROM_SOURCE",
            },
            {
                "name": "conductor_resistivity_ohm_m", "value": 1.724e-8, "unit": "Ω·m",
                "verification_status": "VERIFIED_FROM_SOURCE",
            },
        ],
    )
    assert report["inputs"]["conductor_cross_section_mm2"]["value"] == 6.0
    assert report["inputs"]["conductor_cross_section_mm2"]["datasheet_candidate"] == 10.0


def test_six_class_catalog_marks_user_design_and_oem_parameters_separately():
    from energy_engine.physics.pv.variable_catalog import get_solar_variable

    ns = get_solar_variable("series_module_count")
    voc = get_solar_variable("voc_v")
    norm_factor = get_solar_variable("pv_circuit_design_factor")
    assert ns["variable_class"] == "A"
    assert ns["extract_from_datasheet"] is False
    assert voc["variable_class"] == "B"
    assert voc["extract_from_datasheet"] is True
    assert norm_factor["variable_class"] == "F"
    assert norm_factor["extract_from_datasheet"] is False


def test_normative_factor_requires_jurisdiction_edition_clause_and_source():
    missing_source = resolve_equation_inputs(
        "EQ-PV-008",
        derived_values={"array_isc_a": 12.0},
        normative_values={"pv_circuit_design_factor": {"value": 1.25}},
    )
    assert missing_source["status"] == "HOLD"
    assert "pv_circuit_design_factor" in missing_source["unverified"]

    verified_source = resolve_equation_inputs(
        "EQ-PV-008",
        derived_values={"array_isc_a": 12.0},
        normative_values={
            "pv_circuit_design_factor": {
                "value": 1.1,
                "unit": "1",
                "jurisdiction": "EXAMPLE-JURISDICTION",
                "standard_id": "EXAMPLE-STD",
                "edition": "EXAMPLE-EDITION",
                "clause_or_table": "EXAMPLE-CLAUSE",
                "source_document": "verified-standard.pdf",
                "page": "123",
                "verification_status": "VERIFIED_NORMATIVE_SOURCE",
            }
        },
    )
    assert verified_source["status"] == "READY"
    assert verified_source["inputs"]["pv_circuit_design_factor"]["provenance"]["edition"] == "EXAMPLE-EDITION"


def test_calculated_cell_temperature_can_be_supplied_by_measurement_without_relabeling_source():
    report = resolve_equation_inputs(
        "EQ-PV-006",
        design_inputs={
            "series_module_count": 2,
            "parallel_string_count": 3,
            "pv_loss_factor": 0.9,
        },
        site_conditions={"irradiance_w_m2": 800.0},
        component_attributes=[
            {"name": "maximum_power_w", "value": 165.0, "unit": "W",
             "verification_status": "VERIFIED_FROM_SOURCE"},
            {"name": "temperature_coefficient_pmax_per_k", "value": -0.004, "unit": "1/K",
             "verification_status": "VERIFIED_FROM_SOURCE"},
        ],
        measurements={"cell_temperature_measured_c": {
            "value": 45.0, "unit": "°C", "provenance": {"sensor": "T-01", "timestamp": "2026-12-04T12:00:00-05:00"}
        }},
    )
    assert report["status"] == "READY"
    assert report["inputs"]["cell_temperature_c"]["value"] == 45.0
    assert report["inputs"]["cell_temperature_c"]["provenance"]["sensor"] == "T-01"


def test_absolute_oem_voc_coefficient_is_normalized_only_with_verified_voc_reference():
    report = resolve_equation_inputs(
        "EQ-PV-004",
        design_inputs={"series_module_count": 10, "design_cell_temperature_c": -10.0},
        component_attributes=[
            {"name": "voc_v", "value": 22.8, "unit": "V",
             "verification_status": "VERIFIED_FROM_SOURCE",
             "provenance": {"file": "module-ds.pdf", "page": 2}},
            {"name": "temperature_coefficient_voc_absolute_v_per_k", "value": -0.07, "unit": "V/K",
             "verification_status": "VERIFIED_FROM_SOURCE",
             "provenance": {"file": "module-ds.pdf", "page": 2}},
        ],
    )
    assert report["status"] == "READY"
    coefficient = report["inputs"]["temperature_coefficient_voc_per_k"]
    assert coefficient["value"] == pytest.approx(-0.07 / 22.8)
    assert coefficient["unit"] == "1/K"
    assert coefficient["source_unit"] == "V/K"


def test_absolute_oem_coefficient_without_verified_stc_reference_stays_hold():
    report = resolve_equation_inputs(
        "EQ-PV-004",
        design_inputs={"series_module_count": 10, "design_cell_temperature_c": -10.0},
        component_attributes=[
            {"name": "voc_v", "value": 22.8, "unit": "V",
             "verification_status": "UNVERIFIED_CANDIDATE"},
            {"name": "temperature_coefficient_voc_absolute_v_per_k", "value": -0.07, "unit": "V/K",
             "verification_status": "VERIFIED_FROM_SOURCE"},
        ],
    )
    assert report["status"] == "HOLD"
    assert "temperature_coefficient_voc_per_k" in report["unverified"]



def test_every_formula_variable_is_registered_in_the_user_variable_catalog():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    variables = json.loads(
        (root / "data" / "catalogs" / "solar_variable_catalog.json").read_text(encoding="utf-8")
    )["variables"]
    formulas = json.loads(
        (root / "data" / "catalogs" / "formula_catalog.json").read_text(encoding="utf-8")
    )["formulas"]
    variable_ids = {item["id"] for item in variables}
    referenced_ids = {
        variable_id
        for formula in formulas
        for variable_id in (*formula["inputs"], formula["output"])
    }
    assert referenced_ids <= variable_ids



def test_every_formula_variable_is_registered_in_the_user_variable_catalog():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    variables = json.loads(
        (root / "data" / "catalogs" / "solar_variable_catalog.json").read_text(encoding="utf-8")
    )["variables"]
    formulas = json.loads(
        (root / "data" / "catalogs" / "formula_catalog.json").read_text(encoding="utf-8")
    )["formulas"]
    variable_ids = {item["id"] for item in variables}
    referenced_ids = {
        variable_id
        for formula in formulas
        for variable_id in (*formula["inputs"], formula["output"])
    }
    assert referenced_ids <= variable_ids


def test_all_physical_count_attributes_are_integer_valued():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    attributes = json.loads(
        (root / "data" / "catalogs" / "attribute_catalog.json").read_text(encoding="utf-8")
    )["attributes"]
    invalid = [
        item["id"]
        for item in attributes
        if item.get("dimension") == "count" and item.get("value_type") != "integer"
    ]
    assert invalid == []



def test_battery_candidate_current_requirements_are_divided_by_parallel_strings():
    from apps.web.views.inverse_design import _auto_supplier_constraints

    result = {
        "values": {
            "battery_bank_nominal_energy_kwh": {"value": 5.12, "unit": "kWh"},
            "battery_modules_series_count": {"value": 1, "unit": "1"},
            "battery_strings_parallel_count": {"value": 2, "unit": "1"},
            "inverter_dc_current_continuous_a": {"value": 100, "unit": "A"},
            "mppt_battery_charge_current_a": {"value": 40, "unit": "A"},
        }
    }
    constraints = _auto_supplier_constraints("Batería LiFePO4", result)
    assert constraints["nominal_energy_kwh"]["value"] == 2.56
    assert constraints["discharge_current_max_a"]["value"] == 50
    assert constraints["charge_current_max_a"]["value"] == 20


def test_inverter_candidate_uses_load_transient_not_selected_inverter_rating():
    from apps.web.views.inverse_design import _auto_supplier_constraints

    result = {
        "values": {
            "ac_load_power_w": {"value": 350, "unit": "W"},
            "load_surge_power_required_w": {"value": 700, "unit": "W"},
            "load_surge_duration_required_s": {"value": 3, "unit": "s"},
            "battery_terminal_voltage_under_load_min_v": {"value": 11.2, "unit": "V"},
            "battery_voltage_range_max_v": {"value": 14.6, "unit": "V"},
        }
    }
    constraints = _auto_supplier_constraints("Inversor DC/AC", result)
    assert constraints["surge_power_w"]["value"] == 700
    assert constraints["inverter_surge_duration_s"]["value"] == 3



def test_esd_supplier_parameters_map_with_explicit_units():
    from energy_engine.sourcing.supplier_search import map_supplier_attributes_to_canonical

    canonical, unmapped = map_supplier_attributes_to_canonical({
        "ESD Contact Discharge": "8 kV",
        "ESD Air Discharge": "15 kV",
        "Line Capacitance": "0.5 pF",
    })
    assert canonical["esd_contact_discharge_kv"]["value"] == 8
    assert canonical["esd_air_discharge_kv"]["value"] == 15
    assert canonical["signal_capacitance_pf"]["value"] == 0.5
    assert unmapped == []



def test_inverse_design_candidate_families_are_catalog_complete():
    from apps.web.views.inverse_design import (
        FAMILY_CANDIDATE_RULES,
        FAMILY_REQUIRED_VARIABLES,
        SUPPLIER_FAMILY_COMPONENT_TYPES,
        _ROLE_SLOTS,
    )
    from energy_engine.catalog.registry import get_attributes, get_component_types
    from energy_engine.physics.pv.variable_catalog import get_solar_variables

    attribute_ids = {item["id"] for item in get_attributes()}
    variable_ids = {item["id"] for item in get_solar_variables()}
    component_type_ids = {item["id"] for item in get_component_types()}

    assert all(component_type in component_type_ids for _, component_type, _ in _ROLE_SLOTS)
    assert all(component_type in component_type_ids for component_type in SUPPLIER_FAMILY_COMPONENT_TYPES.values() if component_type)
    assert all(
        attribute_id in attribute_ids and variable_id in variable_ids
        for rules in FAMILY_CANDIDATE_RULES.values()
        for attribute_id, variable_id, _operator in rules
    )
    assert all(
        variable_id in variable_ids
        for variables in FAMILY_REQUIRED_VARIABLES.values()
        for variable_id in variables
    )
