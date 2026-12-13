from __future__ import annotations

from energy_engine.selection.design_constraints import (
    base_design_constraints,
    calculate_series_parallel_totals,
    derive_selected_component_constraints,
    derive_selected_topology_values,
    enumerate_series_parallel_topologies,
    evaluate_design_constraints,
    evaluate_topology_review_gates,
    validate_component_quantity_topology,
    validate_embedded_electronics_selection,
)


def _value(value, unit="—", status="USER_DECLARED"):
    return {"value": value, "unit": unit, "verification_status": status}


def test_hard_upper_bound_rejects_design_that_exceeds_maximum():
    result = evaluate_design_constraints(
        {"string_voc_cold_v": _value(105.0, "V")},
        [{
            "constraint_id": "MAX-COLD-VOC",
            "variable_id": "string_voc_cold_v",
            "operator": "<=",
            "value": 100.0,
            "unit": "V",
            "severity": "HARD",
        }],
    )
    assert result["status"] == "FAIL"
    assert result["hard_failures"] == 1


def test_between_constraint_rejects_values_outside_user_selected_envelope():
    result = evaluate_design_constraints(
        {"series_module_count": _value(5, "—")},
        [{
            "variable_id": "series_module_count",
            "operator": "between",
            "lower": 1,
            "upper": 4,
            "unit": "—",
            "severity": "HARD",
        }],
    )
    assert result["status"] == "FAIL"


def test_discrete_count_rejects_fractional_quantity():
    result = evaluate_design_constraints(
        {"parallel_string_count": _value(2.5, "—")},
        base_design_constraints(),
    )
    matching = next(
        item for item in result["results"]
        if item["variable_id"] == "parallel_string_count"
    )
    assert matching["status"] == "FAIL"
    assert result["status"] == "FAIL"


def test_unknown_value_is_hold_not_pass():
    result = evaluate_design_constraints(
        {},
        [{
            "variable_id": "rated_current_a",
            "operator": "<=",
            "value": 20,
            "unit": "A",
            "severity": "HARD",
        }],
    )
    assert result["status"] == "HOLD"
    assert result["hard_holds"] == 1


def test_unit_mismatch_is_hold_not_silent_conversion():
    result = evaluate_design_constraints(
        {"rated_voltage_v": _value(60, "V")},
        [{
            "variable_id": "rated_voltage_v",
            "operator": "<=",
            "value": 0.06,
            "unit": "kV",
            "severity": "HARD",
        }],
    )
    assert result["status"] == "HOLD"


def test_forbidden_values_and_categorical_allow_list():
    denied = evaluate_design_constraints(
        {"power_factor_characteristic": _value("LEADING")},
        [{
            "variable_id": "power_factor_characteristic",
            "operator": "not_in",
            "values": ["LEADING"],
            "unit": "—",
            "severity": "HARD",
        }],
    )
    assert denied["status"] == "FAIL"

    allowed = evaluate_design_constraints(
        {"power_factor_characteristic": _value("LAGGING")},
        [{
            "variable_id": "power_factor_characteristic",
            "operator": "in",
            "values": ["LAGGING", "UNITY"],
            "unit": "—",
            "severity": "HARD",
        }],
    )
    assert allowed["status"] == "PASS"


def test_ip500_12_plus_forbids_series_and_parallel_inverter_stacking():
    selected = {
        "inverter": {
            "manufacturer": "EPEVER",
            "model": "IP500-12-Plus",
            "component_type_id": "inverter",
            "quantity": 1,
        }
    }
    constraints, gates = derive_selected_component_constraints(selected)
    values = derive_selected_topology_values(selected)
    assert len(constraints) == 3
    assert values["inverter_units_series_count"]["value"] == 1
    assert values["inverter_units_parallel_count"]["value"] == 1
    assert values["inverter_total_unit_count"]["value"] == 1
    result = evaluate_design_constraints(values, constraints)
    assert result["status"] == "PASS"
    gate_results = evaluate_topology_review_gates(values, gates)
    assert all(item["evaluation_status"] == "PASS" for item in gate_results)


def test_ip500_rejects_multiple_units_even_when_configured_as_one_single_instance():
    selected = {
        "inverter": {
            "manufacturer": "EPEVER",
            "model": "IP500-12-Plus",
            "component_type_id": "inverter",
            "quantity": 2,
        }
    }
    constraints, _ = derive_selected_component_constraints(selected)
    values = derive_selected_topology_values(selected)
    result = evaluate_design_constraints(values, constraints)
    assert result["status"] == "FAIL"
    assert values["inverter_total_unit_count"]["value"] == 2


def test_litech_battery_series_count_is_limited_by_12v_ip500_bus_and_parallel_gate_remains():
    selected = {
        "battery": {
            "manufacturer": "LiTech",
            "model": "LP12100GB001",
            "component_type_id": "battery",
            "quantity": 1,
        },
        "inverter": {
            "manufacturer": "EPEVER",
            "model": "IP500-12-Plus",
            "component_type_id": "inverter",
            "quantity": 1,
        },
    }
    constraints, gates = derive_selected_component_constraints(selected)
    values = derive_selected_topology_values(selected)
    assert values["battery_modules_series_count"]["value"] == 1
    assert values["battery_strings_parallel_count"]["value"] == 1
    assert any(x["variable_id"] == "battery_modules_series_count" for x in constraints)
    gate_results = evaluate_topology_review_gates(values, gates)
    parallel_gate = next(x for x in gate_results if x["gate_id"] == "LITECH-LP12100GB001-STRING-PARALLEL-LIMITS")
    surge_gate = next(x for x in gate_results if x["gate_id"] == "LITECH-LP12100GB001-BMS-SURGE-DURATION")
    assert parallel_gate["evaluation_status"] == "PASS"
    assert surge_gate["evaluation_status"] == "HOLD"


def test_litech_battery_under_load_voltage_must_remain_above_inverter_minimum():
    selected = {
        "battery": {"manufacturer": "LiTech", "model": "LP12100GB001"},
        "inverter": {"manufacturer": "EPEVER", "model": "IP500-12-Plus"},
    }
    constraints, _ = derive_selected_component_constraints(selected)
    values = derive_selected_topology_values(selected)
    values["battery_terminal_voltage_under_load_min_v"] = _value(10.6, "V")
    result = evaluate_design_constraints(values, constraints)
    assert result["status"] == "FAIL"

    values["battery_terminal_voltage_under_load_min_v"] = _value(11.2, "V")
    result = evaluate_design_constraints(values, constraints)
    assert result["status"] == "PASS"


def test_litech_battery_parallel_limit_remains_an_engineering_hold_gate():
    constraints, gates = derive_selected_component_constraints({
        "battery": {
            "manufacturer": "LiTech",
            "model": "LP12100GB001",
            "component_type_id": "battery",
        }
    })
    assert constraints == []
    assert any(item["status"] == "HOLD" for item in gates)


def test_xtra_xds2_variant_is_not_promoted_without_exact_oem_confirmation():
    constraints, gates = derive_selected_component_constraints({
        "mppt": {
            "manufacturer": "EPEVER",
            "model": "XTRA2210N-XDS2",
            "component_type_id": "mppt_controller",
        }
    })
    assert constraints == []
    assert gates[0]["gate_id"] == "EPEVER-XTRA2210N-XDS2-EXACT-VARIANT"
    assert gates[0]["status"] == "HOLD"


def test_series_parallel_totals_are_calculated_only_from_positive_integers():
    result = calculate_series_parallel_totals({
        "series_module_count": _value(4),
        "parallel_string_count": _value(3),
        "battery_modules_series_count": _value(1),
        "battery_strings_parallel_count": _value(2),
    })
    assert result["pv_module_total_count"] == 12
    assert result["battery_module_total_count"] == 2


def test_missing_one_topology_dimension_does_not_guess_total_count():
    result = calculate_series_parallel_totals({
        "series_module_count": _value(4),
        "parallel_string_count": _value(None),
    })
    assert result["pv_module_total_count"] is None



def test_pv_selected_commercial_quantity_must_equal_series_times_parallel_counts():
    selected = {
        "pv_module": {
            "component_id": "PV-1",
            "component_type_id": "pv_module",
            "manufacturer": "CSUN",
            "model": "CSUN165-36M",
            "quantity": 12,
        }
    }
    valid = validate_component_quantity_topology(
        selected,
        {
            "series_module_count": _value(4),
            "parallel_string_count": _value(3),
        },
    )
    assert valid[0]["status"] == "PASS"
    assert valid[0]["series_parallel_notation"] == "4S × 3P"

    invalid = validate_component_quantity_topology(
        selected,
        {
            "series_module_count": _value(4),
            "parallel_string_count": _value(2),
        },
    )
    assert invalid[0]["status"] == "FAIL"
    assert "12" in invalid[0]["message"]


def test_battery_quantity_must_equal_modules_in_series_times_parallel_strings():
    selected = {
        "battery_bank": {
            "component_id": "BAT-1",
            "component_type_id": "battery",
            "manufacturer": "LiTech",
            "model": "LP12100GB001",
            "quantity": 2,
        }
    }
    result = validate_component_quantity_topology(
        selected,
        {
            "battery_modules_series_count": _value(1),
            "battery_strings_parallel_count": _value(2),
        },
    )
    assert result[0]["status"] == "PASS"
    assert result[0]["topology_total"] == 2


def test_component_quantity_topology_holds_when_any_topology_dimension_is_missing():
    result = validate_component_quantity_topology(
        {
            "pv_module": {
                "component_type_id": "pv_module",
                "manufacturer": "CSUN",
                "model": "CSUN165-36M",
                "quantity": 12,
            }
        },
        {"series_module_count": _value(4)},
    )
    assert result[0]["status"] == "HOLD"


def test_embedded_electronics_requires_two_separate_rs485_and_auxiliary_roles():
    result = validate_embedded_electronics_selection({
        "rs485_mppt": {"component_type_id": "rs485_transceiver", "manufacturer": "Example", "model": "ISO-A"},
        "rs485_ac_meter": {"component_type_id": "rs485_transceiver", "manufacturer": "Example", "model": "ISO-A"},
    })
    statuses = {item["slot_id"]: item["status"] for item in result}
    assert statuses["rs485_mppt"] == "CANDIDATE"
    assert statuses["rs485_ac_meter"] == "CANDIDATE"
    assert statuses["embedded_devkit"] == "HOLD"
    assert statuses["rs485_bms"] == "OPTIONAL_NOT_SELECTED"



def test_series_parallel_factor_pairs_enumerate_only_exact_integer_topologies():
    options = enumerate_series_parallel_topologies(
        12,
        series_variable="series_module_count",
        parallel_variable="parallel_string_count",
    )
    assert [item["notation"] for item in options] == [
        "1S × 12P",
        "2S × 6P",
        "3S × 4P",
        "4S × 3P",
        "6S × 2P",
        "12S × 1P",
    ]
    assert all(item["series_count"] * item["parallel_count"] == 12 for item in options)


def test_series_parallel_factor_pairs_obey_hard_user_limits():
    options = enumerate_series_parallel_topologies(
        12,
        series_variable="series_module_count",
        parallel_variable="parallel_string_count",
        constraints=[
            {
                "constraint_id": "MAX-NS",
                "variable_id": "series_module_count",
                "operator": "<=",
                "value": 4,
                "unit": "—",
                "severity": "HARD",
            },
            {
                "constraint_id": "MAX-NP",
                "variable_id": "parallel_string_count",
                "operator": "<=",
                "value": 4,
                "unit": "—",
                "severity": "HARD",
            },
        ],
    )
    assert [item["notation"] for item in options] == ["3S × 4P", "4S × 3P"]


def test_series_parallel_topology_rejects_fractional_total_count():
    assert enumerate_series_parallel_topologies(
        12.5,  # type: ignore[arg-type]
        series_variable="series_module_count",
        parallel_variable="parallel_string_count",
    ) == []


def test_selected_mppt_quantity_is_recorded_as_integer_unit_count():
    selected = {
        "mppt": {
            "component_id": "MPPT-1",
            "component_type_id": "mppt_controller",
            "manufacturer": "EPEVER",
            "model": "XTRA2210N-XDS2",
            "quantity": 2,
        }
    }
    values = derive_selected_topology_values(selected)
    assert values["mppt_controller_unit_count"]["value"] == 2



def test_unrelated_hard_constraints_do_not_remove_pv_factor_pairs():
    options = enumerate_series_parallel_topologies(
        12,
        series_variable="series_module_count",
        parallel_variable="parallel_string_count",
        constraints=base_design_constraints() + [{
            "constraint_id": "MAX-INVERTER-UNITS",
            "variable_id": "inverter_total_unit_count",
            "operator": "==",
            "value": 1,
            "unit": "—",
            "severity": "HARD",
        }],
    )
    assert len(options) == 6



def test_mppt_quantity_is_audited_against_selected_physical_units():
    selected = {
        "mppt": {
            "component_id": "MPPT-2",
            "component_type_id": "mppt_controller",
            "manufacturer": "Example",
            "model": "MPPT-20A",
            "quantity": 2,
        }
    }
    values = {"mppt_controller_unit_count": _value(2)}
    result = validate_component_quantity_topology(selected, values)
    assert result[0]["status"] == "PASS"


def test_inverter_parallel_topology_requires_oem_permission_review():
    selected = {
        "inverter": {
            "component_id": "INV-2",
            "component_type_id": "inverter",
            "manufacturer": "Example",
            "model": "Inverter-500",
            "quantity": 2,
        }
    }
    constraints, gates = derive_selected_component_constraints(selected)
    assert constraints == []
    values = {
        "inverter_total_unit_count": _value(2),
        "inverter_units_series_count": _value(1),
        "inverter_units_parallel_count": _value(2),
    }
    quantity = validate_component_quantity_topology(selected, values)
    assert quantity[0]["status"] == "PASS"
    evaluated = evaluate_topology_review_gates(values, gates)
    parallel = next(x for x in evaluated if x["gate_id"].endswith("PARALLEL-PERMISSION"))
    assert parallel["evaluation_status"] == "HOLD"



def test_battery_factor_pairs_use_dimensionless_count_units():
    options = enumerate_series_parallel_topologies(
        4,
        series_variable="battery_modules_series_count",
        parallel_variable="battery_strings_parallel_count",
        constraints=[],
    )
    assert [(item["series_count"], item["parallel_count"]) for item in options] == [
        (1, 4), (2, 2), (4, 1)
    ]

def test_single_litech_battery_has_admissible_1s1p_topology_with_ip500():
    selected = {
        "battery": {
            "manufacturer": "LiTech",
            "model": "LP12100GB001",
            "component_type_id": "battery",
            "quantity": 1,
        },
        "inverter": {
            "manufacturer": "EPEVER",
            "model": "IP500-12-Plus",
            "component_type_id": "inverter",
            "quantity": 1,
        },
    }
    component_constraints, _ = derive_selected_component_constraints(selected)
    active_constraints = base_design_constraints() + component_constraints

    base_report = evaluate_design_constraints(
        {
            "series_module_count": _value(1, "—"),
            "parallel_string_count": _value(1, "—"),
            "battery_modules_series_count": _value(1, "1"),
            "battery_strings_parallel_count": _value(1, "1"),
            "inverter_units_series_count": _value(1, "—"),
            "inverter_units_parallel_count": _value(1, "—"),
            "inverter_total_unit_count": _value(1, "—"),
            "battery_terminal_voltage_under_load_min_v": _value(11.2, "V"),
        },
        active_constraints,
    )
    assert base_report["status"] == "PASS"

    options = enumerate_series_parallel_topologies(
        1,
        series_variable="battery_modules_series_count",
        parallel_variable="battery_strings_parallel_count",
        constraints=active_constraints,
    )
    assert [(item["series_count"], item["parallel_count"]) for item in options] == [(1, 1)]


def test_ip500_topology_seed_uses_exact_identity_when_component_type_is_missing():
    selected = {
        "inverter": {
            "manufacturer": "EPEVER",
            "model": "IP500-12-Plus",
            "quantity": 1,
        }
    }
    values = derive_selected_topology_values(selected)
    assert values["inverter_total_unit_count"]["value"] == 1
    assert values["inverter_units_series_count"]["value"] == 1
    assert values["inverter_units_parallel_count"]["value"] == 1
    constraints, _ = derive_selected_component_constraints(selected)
    assert evaluate_design_constraints(values, constraints)["status"] == "PASS"

