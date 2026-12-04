from energy_engine.selection.universal_requirements import evaluate_requirement


def test_unverified_data_stays_hold_even_if_numeric_value_meets_limit():
    component = {
        "component_id": "c-1",
        "manufacturer": "Any maker",
        "model": "X",
        "attributes": [{
            "name": "rated_power",
            "value": 5000,
            "unit": "W",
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
            "unit": "W",
            "verification_status": "VERIFIED_FROM_SOURCE",
        }],
    }
    result = evaluate_requirement(component, {
        "attribute": "rated_power", "operator": ">=", "value": 4000, "unit": "W"
    })
    assert result["status"] == "PASS"


def test_convertible_engineering_units_are_normalized_before_comparison():
    component = {
        "component_id": "c-1",
        "attributes": [{
            "name": "rated_power",
            "value": 5,
            "unit": "kW",
            "verification_status": "VERIFIED_FROM_SOURCE",
        }],
    }
    result = evaluate_requirement(component, {
        "attribute": "rated_power", "operator": ">=", "value": 4000, "unit": "W"
    })
    assert result["status"] == "PASS"
    assert result["converted_value"] == 5000


def test_incompatible_dimensions_stay_hold():
    component = {
        "component_id": "c-1",
        "attributes": [{
            "name": "rated_power",
            "value": 5,
            "unit": "kW",
            "verification_status": "VERIFIED_FROM_SOURCE",
        }],
    }
    result = evaluate_requirement(component, {
        "attribute": "rated_power", "operator": ">=", "value": 12, "unit": "V"
    })
    assert result["status"] == "HOLD"


def test_celsius_and_kelvin_convert_for_absolute_temperature():
    component = {
        "component_id": "c-1",
        "attributes": [{
            "name": "cell_temperature",
            "value": 25,
            "unit": "°C",
            "verification_status": "VERIFIED_FROM_SOURCE",
        }],
    }
    result = evaluate_requirement(component, {
        "attribute": "cell_temperature", "operator": ">=", "value": 298, "unit": "K"
    })
    assert result["status"] == "PASS"
    assert abs(result["converted_value"] - 298.15) < 1e-9

def test_unitless_numeric_attribute_cannot_pass_a_numeric_requirement():
    component = {
        "component_id": "c-1",
        "attributes": [{
            "name": "rated_power",
            "value": 5000,
            "unit": None,
            "verification_status": "VERIFIED_FROM_SOURCE",
        }],
    }
    result = evaluate_requirement(component, {
        "attribute": "rated_power", "operator": ">=", "value": 4000, "unit": None
    })
    assert result["status"] == "HOLD"
    assert "unidades" in result["reason"].lower()


def test_unitless_categorical_attribute_can_be_compared_by_exact_equality():
    component = {
        "component_id": "c-1",
        "attributes": [{
            "name": "battery_chemistry",
            "value": "LiFePO4",
            "unit": None,
            "verification_status": "VERIFIED_FROM_SOURCE",
        }],
    }
    result = evaluate_requirement(component, {
        "attribute": "battery_chemistry",
        "operator": "==",
        "value": "LiFePO4",
        "unit": None,
    })
    assert result["status"] == "PASS"
    assert result["actual_value"] == "LiFePO4"

