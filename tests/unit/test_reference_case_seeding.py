from types import SimpleNamespace

from apps.web.views import inverse_design


def test_ng_demo_seed_preselects_six_roles_and_enriches_legacy_records(monkeypatch):
    state = {
        "ese_components": {},
        "ese_project": {},
    }
    monkeypatch.setattr(inverse_design, "st", SimpleNamespace(session_state=state))

    added, existing = inverse_design._seed_reference_case()

    assert added == 6
    assert existing == 0
    components = state["ese_components"]
    assert len(components) == 6

    expected_slots = {
        "pv_module": "NG165:PV-MOD-001",
        "mppt_controller": "NG165:MPPT-001",
        "battery_bank": "NG165:BESS-001",
        "inverter_main": "NG165:INV-001",
        "ac_meter": "NG165:MTR-AC-001",
        "embedded_devkit": "NG165:DAQ-001",
    }
    for slot_id, component_id in expected_slots.items():
        assert state[f"inverse-anchor-{slot_id}"] == component_id
        assert state["inverse_component_quantities"][slot_id] == 1

    assert components["NG165:PV-MOD-001"]["image_url"]
    assert components["NG165:MPPT-001"]["image_url"]
    assert components["NG165:BESS-001"]["image_status"] == "EXACT_IMAGE_PENDING"
    assert components["NG165:INV-001"]["image_status"] == "FAMILY_VARIANT_REFERENCE"

    # Simulate an older session record with missing datasheet attributes/image metadata.
    battery = components["NG165:BESS-001"]
    battery["image_status"] = None
    battery["image_caption"] = None
    battery["image_source_url"] = None
    battery["attributes"] = [
        item for item in battery["attributes"]
        if item.get("name") not in {"battery_voltage_min_v", "battery_voltage_max_v"}
    ]
    battery["attributes"].append({
        "name": "user_owned_parameter",
        "value": 17,
        "unit": "A",
        "verification_status": "USER_DECLARED",
    })

    # Preserve a user-owned component selection and photograph on restore.
    components["USER:PV"] = {
        "component_id": "USER:PV",
        "component_type_id": "pv_module",
        "category": "pv_module",
        "manufacturer": "User",
        "model": "Custom PV",
        "image_url": "https://example.invalid/user-owned-image.png",
        "image_status": "USER_UPLOADED",
        "image_caption": "Fotografía añadida por el usuario.",
        "attributes": [],
        "quantity": 1,
    }
    state["inverse-anchor-pv_module"] = "USER:PV"

    added_again, existing_again = inverse_design._seed_reference_case()

    assert added_again == 0
    assert existing_again == 6
    assert state["inverse-anchor-pv_module"] == "USER:PV"
    assert components["USER:PV"]["image_url"] == "https://example.invalid/user-owned-image.png"
    assert components["NG165:BESS-001"]["image_status"] == "EXACT_IMAGE_PENDING"
    assert components["NG165:BESS-001"]["image_caption"]
    restored_attributes = {
        item.get("name"): item for item in components["NG165:BESS-001"]["attributes"]
    }
    assert {"battery_voltage_min_v", "battery_voltage_max_v", "user_owned_parameter"} <= set(restored_attributes)
    assert restored_attributes["user_owned_parameter"]["value"] == 17

    mppt_attributes = {
        item.get("name"): item for item in components["NG165:MPPT-001"]["attributes"]
    }
    assert mppt_attributes["system_nominal_voltage_options"]["value"] == [12, 24]
    assert "battery_voltage_min_v" not in mppt_attributes
    assert "battery_voltage_max_v" not in mppt_attributes

    meter_attributes = {
        item.get("name"): item for item in components["NG165:MTR-AC-001"]["attributes"]
    }
    assert meter_attributes["operating_voltage_min_v"]["value"] == 85
    assert meter_attributes["operating_voltage_max_v"]["value"] == 276
    assert meter_attributes["rated_current_a"]["value"] == 5
    assert meter_attributes["maximum_direct_current_a"]["value"] == 45
