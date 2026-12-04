from energy_engine.selection.universal_requirements import evaluate_requirement


def test_unverified_data_stays_hold_even_if_numeric_value_meets_limit():
    component = {
        "component_id": "c-1",
        "manufacturer": "Any maker",
        "model": "X",
        "attributes": [{
            "name": "rated_power",
            "value": 5000,
            "verification_status": "UNVERIFIED_CANDIDATE",
        }],
    }
    result = evaluate_requirement(component, {
        "attribute": "rated_power", "operator": ">=", "value": 4000, "unit": "W"
    })
    assert result["status"] == "HOLD"


def test_verified_requirement_passes():
    component = {
        "component_id": "c-1",
        "attributes": [{
            "name": "rated_power",
            "value": 5000,
            "verification_status": "VERIFIED_FROM_SOURCE",
        }],
    }
    result = evaluate_requirement(component, {
        "attribute": "rated_power", "operator": ">=", "value": 4000, "unit": "W"
    })
    assert result["status"] == "PASS"
