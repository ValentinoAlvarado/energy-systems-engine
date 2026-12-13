import pytest

from energy_engine.selection.candidate_filter import (
    evaluate_candidate_constraints,
    evaluate_component_candidate,
)


def test_local_component_attribute_list_can_pass_preliminary_filter():
    component = {
        "manufacturer": "Example",
        "model": "DC-100",
        "attributes": [
            {
                "name": "dc_input_voltage_max_v",
                "value": 100,
                "unit": "V",
                "verification_status": "UNVERIFIED_CANDIDATE",
            }
        ],
    }
    result = evaluate_component_candidate(
        component,
        {
            "dc_input_voltage_max_v": {
                "operator": ">=",
                "value": 80,
                "unit": "V",
                "source_variable": "string_voc_cold_v",
            }
        },
    )
    assert result["status"] == "CANDIDATE_PASS"
    assert result["checks"][0]["verification_status"] == "UNVERIFIED_CANDIDATE"


def test_local_component_that_violates_a_hard_filter_is_candidate_fail():
    result = evaluate_component_candidate(
        {
            "attributes": {
                "pv_input_voltage_max_v": {
                    "value": 60,
                    "unit": "V",
                    "verification_status": "VERIFIED_FROM_SOURCE",
                }
            }
        },
        {
            "pv_input_voltage_max_v": {
                "operator": ">=",
                "value": 90,
                "unit": "V",
            }
        },
    )
    assert result["status"] == "CANDIDATE_FAIL"


def test_missing_local_attribute_remains_hold_not_pass():
    result = evaluate_component_candidate(
        {"attributes": []},
        {"rated_current_a": {"operator": ">=", "value": 20, "unit": "A"}},
    )
    assert result["status"] == "HOLD"
    assert result["checks"][0]["status"] == "HOLD"


def test_unit_mismatch_is_hold_without_implicit_conversion():
    result = evaluate_candidate_constraints(
        {
            "canonical_attributes": {
                "rated_voltage_v": {"value": 0.06, "unit": "kV"}
            }
        },
        {"rated_voltage_v": {"operator": ">=", "value": 48, "unit": "V"}},
    )
    assert result["status"] == "HOLD"


@pytest.mark.parametrize("invalid", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_candidate_values_remain_hold(invalid):
    result = evaluate_candidate_constraints(
        {"canonical_attributes": {"rated_voltage_v": {"value": invalid, "unit": "V"}}},
        {"rated_voltage_v": {"operator": ">=", "value": 48, "unit": "V"}},
    )
    assert result["status"] == "HOLD"


def test_between_and_membership_operators_are_supported():
    candidate = {
        "canonical_attributes": {
            "operating_temperature_c": {"value": 35, "unit": "°C"},
            "connector_type": {"value": "MC4", "unit": "—"},
        }
    }
    result = evaluate_candidate_constraints(
        candidate,
        {
            "operating_temperature_c": {
                "operator": "between",
                "lower": -20,
                "upper": 60,
                "unit": "°C",
            },
            "connector_type": {
                "operator": "in",
                "values": ["MC4", " compatible equivalent "],
                "unit": "—",
            },
        },
    )
    assert result["status"] == "CANDIDATE_PASS"


def test_no_parametric_constraints_never_means_compatible():
    result = evaluate_component_candidate({"attributes": []}, {})
    assert result["status"] == "HOLD"
