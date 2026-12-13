from types import SimpleNamespace

from apps.web.views import inverse_design


def test_ng_demo_seed_preselects_five_electrical_roles_and_enriches_legacy_records(monkeypatch):
    state = {
        "ese_components": {},
        "ese_project": {},
    }
    monkeypatch.setattr(inverse_design, "st", SimpleNamespace(session_state=state))

    added, existing = inverse_design._seed_reference_case()

    assert added == 5
    assert existing == 0
    components = state["ese_components"]
    assert len(components) == 5
    assert "NG165:DAQ-001" not in components
    assert "inverse-anchor-embedded_devkit" not in state

    expected_slots = {
        "pv_module": "NG165:PV-MOD-001",
        "mppt_controller": "NG165:MPPT-001",
        "battery_bank": "NG165:BESS-001",
        "inverter_main": "NG165:INV-001",
        "ac_meter": "NG165:MTR-AC-001",
    }
    for slot_id, component_id in expected_slots.items():
        assert state[f"inverse-anchor-{slot_id}"] == component_id
        assert state["inverse_component_quantities"][slot_id] == 1

    assert components["NG165:PV-MOD-001"]["image_url"]
    assert components["NG165:MPPT-001"]["image_url"]
    assert components["NG165:BESS-001"]["image_status"] == "EXACT_IMAGE_PENDING"
    assert components["NG165:INV-001"]["image_status"] == "FAMILY_VARIANT_REFERENCE"
    mppt_profile = components["NG165:MPPT-001"]["connectivity_profiles"][0]
    assert mppt_profile["verification_status"] == "VERIFIED_FROM_SOURCE"
    assert mppt_profile["bus_segment"] == "EPEVER_RS485_115200"
    assert mppt_profile["serial_configuration"]["baud_rate_bps"] == 115200

    inverter_profile = components["NG165:INV-001"]["connectivity_profiles"][0]
    assert inverter_profile["verification_status"] == "VERIFIED_FROM_SOURCE"
    assert inverter_profile["bus_segment"] == "EPEVER_RS485_115200"
    assert inverter_profile["serial_configuration"]["default_slave_address"] == 3

    meter_profile = components["NG165:MTR-AC-001"]["connectivity_profiles"][0]
    assert meter_profile["verification_status"] == "VERIFIED_FROM_SOURCE"
    assert meter_profile["protocol"] == "Modbus RTU"
    assert meter_profile["bus_segment"] == "EASTRON_RS485_9600"

    battery_profile = components["NG165:BESS-001"]["connectivity_profiles"][0]
    assert battery_profile["verification_status"] == "UNVERIFIED"
    assert battery_profile["serial_configuration"] is None

    pv_attributes = {
        item.get("name"): item for item in components["NG165:PV-MOD-001"]["attributes"]
    }
    assert pv_attributes["maximum_power_w"]["value"] == 165
    assert pv_attributes["vmp_v"]["value"] == 18.95
    assert pv_attributes["imp_a"]["value"] == 8.71
    assert all(
        pv_attributes[name]["verification_status"] == "VERIFIED_FROM_SOURCE"
        for name in ("maximum_power_w", "vmp_v", "imp_a", "voc_v", "isc_a")
    )

    mppt_attributes = {
        item.get("name"): item for item in components["NG165:MPPT-001"]["attributes"]
    }
    assert mppt_attributes["charge_current_max_a"]["value"] == 20
    assert mppt_attributes["pv_input_voltage_max_v"]["value"] == 100
    assert mppt_attributes["pv_open_circuit_voltage_max_at_25c_v"]["value"] == 92
    assert mppt_attributes["pv_input_power_max_at_12v_w"]["value"] == 260
    assert mppt_attributes["pv_input_power_max_at_24v_w"]["value"] == 520
    assert mppt_attributes["mppt_voltage_min_offset_from_battery_v"]["value"] == 2
    assert mppt_attributes["mppt_voltage_max_v"]["value"] == 72
    assert mppt_attributes["lithium_system_voltage_auto_detect_supported"]["value"] is False
    assert mppt_attributes["charge_current_max_a"]["verification_status"] == "VERIFIED_FROM_SOURCE"

    inverter_attributes = {
        item.get("name"): item for item in components["NG165:INV-001"]["attributes"]
    }
    assert inverter_attributes["inverter_continuous_power_w"]["value"] == 500
    assert inverter_attributes["inverter_surge_power_w"]["value"] == 1000
    assert inverter_attributes["inverter_surge_duration_s"]["value"] == 5
    assert inverter_attributes["dc_input_voltage_min_v"]["value"] == 10.8
    assert inverter_attributes["dc_input_voltage_max_v"]["value"] == 16
    assert inverter_attributes["inverter_continuous_power_w"]["verification_status"] == "VERIFIED_FROM_SOURCE"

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

    # A session from the prior release may still contain an unverified
    # connectivity profile. The reference baseline must promote it when
    # documented source-backed evidence is now available.
    mppt_profile["verification_status"] = "UNVERIFIED"
    mppt_profile["connector"] = "RJ45 (legacy placeholder)"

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
    assert existing_again == 5
    assert mppt_profile["verification_status"] == "VERIFIED_FROM_SOURCE"
    assert mppt_profile["connector"].startswith("RJ45; pins 1/2 +5V")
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
    assert meter_attributes["measurement_current_min_a"]["value"] == 0.15
    assert meter_attributes["measurement_starting_current_a"]["value"] == 0.04
    assert meter_attributes["modbus_baud_min_bps"]["value"] == 2400
    assert meter_attributes["modbus_baud_max_bps"]["value"] == 38400

    # A legacy candidate with the same value is upgraded to source-backed evidence,
    # while the user-owned parameters above remain untouched.
    inverter_attributes["inverter_continuous_power_w"]["verification_status"] = "UNVERIFIED_CANDIDATE"
    components["NG165:INV-001"]["attributes"] = list(inverter_attributes.values())
    components["NG165:INV-001"]["image_url"] = (
        "https://www.exasoft.cz/epever-ipower-ip500-12-plus-t-menic-12v-230v-0-5kw-cista-sinus_ie16512987.jpg"
    )
    inverse_design._seed_reference_case()
    assert components["NG165:INV-001"]["image_url"].startswith(
        "https://www.jabloshop.cz/image/cache/"
    )
    refreshed_inverter_attributes = {
        item.get("name"): item
        for item in components["NG165:INV-001"]["attributes"]
    }
    assert refreshed_inverter_attributes["inverter_continuous_power_w"]["verification_status"] == "VERIFIED_FROM_SOURCE"




def test_component_media_frame_uses_local_vector_fallback_and_full_width_photo(monkeypatch):
    calls = {"markup": [], "captions": []}

    class FakeStreamlit:
        @staticmethod
        def markdown(value, **kwargs):
            calls["markup"].append(value)

        @staticmethod
        def caption(value):
            calls["captions"].append(value)

    monkeypatch.setattr(inverse_design, "st", FakeStreamlit())
    inverse_design._render_component_visual(
        {
            "image_url": "https://assets.example.test/inverter.jpg",
            "image_status": "FAMILY_VARIANT_REFERENCE",
            "image_source_url": "https://vendor.example.test/inverter",
        },
        component_type="inverter_main",
    )

    markup = calls["markup"][-1]
    assert 'class="ese-product-media-frame"' in markup
    assert 'class="ese-product-photo"' in markup
    assert "assets.example.test/inverter.jpg" in markup
    assert "<svg" in markup
    assert "DC / AC" in markup
    assert "style=" in markup
    assert "background-image:url" in markup
    assert "variant" in calls["captions"][-1].lower()

    calls["markup"].clear()
    calls["captions"].clear()
    inverse_design._render_component_visual(
        {
            "image_url": None,
            "image_status": "EXACT_IMAGE_PENDING",
            "image_source_url": "https://vendor.example.test/battery",
        },
        component_type="battery",
    )
    fallback = calls["markup"][-1]
    assert 'class="ese-product-media-frame"' in fallback
    assert 'class="ese-product-photo"' not in fallback
    assert "<svg" in fallback
    assert "LiFePO" in fallback
    assert "fotografía exacta pendiente" in calls["captions"][-1].lower()

    calls["markup"].clear()
    calls["captions"].clear()
    inverse_design._render_component_visual(None, component_type="rs485_mppt")
    assert "<svg" in calls["markup"][-1]
    assert "RS-485" in calls["markup"][-1]
    assert "selecciona un MPN" in calls["captions"][-1]
