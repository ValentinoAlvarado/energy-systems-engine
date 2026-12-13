from __future__ import annotations

from energy_engine.selection.design_constraints import (
    base_design_constraints,
    calculate_series_parallel_totals,
    derive_selected_component_constraints,
    derive_selected_topology_values,
    evaluate_design_constraints,
    evaluate_topology_review_gates,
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
    assert gates == []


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
