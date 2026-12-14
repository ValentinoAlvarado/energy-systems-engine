from types import SimpleNamespace

from apps.web.views import inverse_design


def test_ng_demo_seed_preselects_five_base_roles_and_temporary_ac_load(monkeypatch):
    state = {
        "ese_components": {},
        "ese_project": {},
    }
    monkeypatch.setattr(inverse_design, "st", SimpleNamespace(session_state=state))

    added, existing = inverse_design._seed_reference_case()

    assert added == 18
    assert existing == 0
    components = state["ese_components"]
    assert len(components) == 18
    assert all(
        component["record_status"] == "APPROVED_REFERENCE_BASELINE"
        and component["engineering_approval_status"] == "APPROVED_FOR_CONTROLLED_BENCH_TEST"
        for component in components.values()
    )
    assert "NG165:DAQ-001" not in components
    assert "inverse-anchor-embedded_devkit" not in state

    expected_slots = {
        "pv_module": "NG165:PV-MOD-001",
        "mppt_controller": "NG165:MPPT-001",
        "battery_bank": "NG165:BESS-001",
        "inverter_main": "NG165:INV-001",
        "ac_meter": "NG165:MTR-AC-001",
        "electrical_load": "NG165:LOAD-AC-001",
        "pv_cabling": "NG165:PV-CABLE-PAIR-001",
        "battery_dc_cabling": "NG165:BATT-CABLE-001",
        "battery_main_fuse": "NG165:BAT-FUSE-001",
        "battery_main_breaker": "NG165:BAT-MCB-001",
        "battery_disconnect": "NG165:BAT-DISC-001",
        "dc_busbar": "NG165:DC-BUSBAR-001",
        "ac_distribution_board": "NG165:AC-BOARD-001",
        "ac_cabling": "NG165:AC-CABLE-PAIR-001",
        "circuit_breaker": "NG165:AC-MCB-001",
        "pv_disconnect": "NG165:PV-DISC-001",
        "grounding_conductor": "NG165:PE-CABLE-001",
        "terminal_blocks": "NG165:TERM-RNB8-6S-001",
    }
    for slot_id, component_id in expected_slots.items():
        assert state[f"inverse-anchor-{slot_id}"] == component_id
        expected_quantities = {
            "pv_cabling": 2,
            "battery_dc_cabling": 2,
            "dc_busbar": 2,
            "ac_cabling": 2,
            "terminal_blocks": 4,
        }
        assert state["inverse_component_quantities"][slot_id] == expected_quantities.get(slot_id, 1)

    assert components["NG165:PV-MOD-001"].get("image_url") is None
    assert components["NG165:PV-MOD-001"]["image_status"] == "CATEGORY_VECTOR_EXACT_MODEL_PHOTO_PENDING"
    assert components["NG165:MPPT-001"]["image_url"]
    assert components["NG165:BESS-001"]["image_status"] == "EXACT_IMAGE_PENDING"
    assert components["NG165:INV-001"].get("image_url") is None
    assert components["NG165:INV-001"]["image_status"] == "CATEGORY_VECTOR_EXACT_MODEL_PHOTO_PENDING"
    assert components["NG165:MPPT-001"]["connectivity_profiles"][0]["verification_status"] == "UNVERIFIED"
    assert components["NG165:MTR-AC-001"]["connectivity_profiles"][0]["protocol"] == "Modbus RTU"

    load = components["NG165:LOAD-AC-001"]
    assert load["component_type_id"] == "electrical_load"
    assert load["selection_status"] == "SELECTED"
    load_attributes = {item.get("name"): item for item in load["attributes"]}
    assert load_attributes["rated_power_w"]["value"] == 100
    assert load_attributes["rated_power_w"]["verification_status"] == "VERIFIED_FROM_OEM"
    assert load_attributes["ac_voltage_v"]["value"] == 220
    assert load_attributes["ac_voltage_v"]["verification_status"] == "VERIFIED_FROM_OEM"
    assert load_attributes["power_factor"]["value"] == 1.0
    assert load_attributes["power_factor"]["verification_status"] == "PROJECT_ASSUMPTION"
    assert load["oem_verification_status"] == "VERIFIED_FROM_OEM"
    assert load["product_code"] == "920056542905"
    assert load["procurement_status"] == "RETAILER_LISTS_IN_STOCK_NOT_PURCHASED_CONFIRM_AT_CHECKOUT"
    assert load["supplier_source_url"].startswith("https://globaltec.com.pe/")
    assert load["manufacturer_source_url"].startswith("https://www.signify.com/")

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
    assert mppt_attributes["pv_rated_charge_power_max_at_12v_w"]["value"] == 260
    assert mppt_attributes["pv_rated_charge_power_max_at_24v_w"]["value"] == 520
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
        if item.get("name") not in {"battery_charge_voltage_min_v", "battery_charge_voltage_max_v"}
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
    assert existing_again == 18
    assert state["inverse-anchor-pv_module"] == "USER:PV"
    assert components["USER:PV"]["image_url"] == "https://example.invalid/user-owned-image.png"
    assert components["NG165:BESS-001"]["image_status"] == "EXACT_IMAGE_PENDING"
    assert components["NG165:BESS-001"]["image_caption"]
    restored_attributes = {
        item.get("name"): item for item in components["NG165:BESS-001"]["attributes"]
    }
    assert {"battery_charge_voltage_min_v", "battery_charge_voltage_max_v", "user_owned_parameter"} <= set(restored_attributes)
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
    assert components["NG165:INV-001"]["image_url"] is None
    assert components["NG165:INV-001"]["image_status"] == "CATEGORY_VECTOR_EXACT_MODEL_PHOTO_PENDING"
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
    assert "fotografía exacta del mpn pendiente" in calls["captions"][-1].lower()

    calls["markup"].clear()
    calls["captions"].clear()
    inverse_design._render_component_visual(None, component_type="rs485_mppt")
    assert "<svg" in calls["markup"][-1]
    assert "RS-485" in calls["markup"][-1]
    assert "selecciona un MPN" in calls["captions"][-1]



def test_material_assets_are_scoped_to_their_actual_circuits_and_preserve_gauges(monkeypatch):
    state = {"ese_components": {}, "ese_project": {}}
    monkeypatch.setattr(inverse_design, "st", SimpleNamespace(session_state=state))

    added, existing = inverse_design._seed_reference_case()
    components = state["ese_components"]
    pv = components["NG165:PV-CABLE-PAIR-001"]
    battery = components["NG165:BATT-CABLE-001"]
    fuse = components["NG165:BAT-FUSE-001"]
    breaker = components["NG165:BAT-MCB-001"]
    disconnect = components["NG165:BAT-DISC-001"]
    busbars = components["NG165:DC-BUSBAR-001"]
    board = components["NG165:AC-BOARD-001"]
    ac_cable = components["NG165:AC-CABLE-PAIR-001"]
    ac_breaker = components["NG165:AC-MCB-001"]

    assert added == 18
    assert existing == 0
    assert pv["applicable_slots"] == ["pv_cabling"]
    assert pv["quantity"] == 2
    assert battery["applicable_slots"] == ["battery_dc_cabling"]
    assert battery["quantity"] == 2
    assert fuse["selection_status"] == "SELECTED"
    assert fuse["product_code"] == "TJN100 + TM30100-1CR"
    assert breaker["applicable_slots"] == ["battery_main_breaker"]
    assert breaker["product_code"] == "A9N61539"
    assert disconnect["product_code"].startswith("8-01-014820")
    assert busbars["quantity"] == 2
    assert board["product_code"] == "1308 B / RHONA 60 02 04"
    assert ac_cable["applicable_slots"] == ["ac_cabling"]
    assert ac_cable["quantity"] == 2
    assert ac_breaker["applicable_slots"] == ["circuit_breaker"]
    assert ac_breaker["product_code"] == "A9F84206"
    assert state["inverse_component_quantities"]["pv_cabling"] == 2
    assert state["inverse_component_quantities"]["battery_dc_cabling"] == 2
    assert state["inverse_component_quantities"]["dc_busbar"] == 2
    assert state["inverse_component_quantities"]["ac_cabling"] == 2
    assert state["inverse-anchor-grounding_conductor"] == "NG165:PE-CABLE-001"
    assert state["inverse-anchor-terminal_blocks"] == "NG165:TERM-RNB8-6S-001"
    assert state["inverse-anchor-pv_disconnect"] == "NG165:PV-DISC-001"
    assert components["NG165:PE-CABLE-001"]["attributes"][0]["value"] == 4
    assert components["NG165:TERM-RNB8-6S-001"]["quantity"] == 4
    assert components["NG165:BESS-001"]["manufacturer"] == "Victron Energy"
    assert components["NG165:BESS-001"]["model"].startswith("Lithium SuperPack NG")
    assert components["NG165:BESS-001"]["engineering_approval_status"] == "APPROVED_FOR_CONTROLLED_BENCH_TEST"


    pv_attrs = {item["name"]: item for item in pv["attributes"]}
    battery_attrs = {item["name"]: item for item in battery["attributes"]}
    assert pv_attrs["conductor_cross_section_mm2"]["value"] == 6
    assert battery_attrs["conductor_cross_section_mm2"]["value"] == 16
    assert "wire_gauge_awg" not in battery_attrs
    assert battery_attrs["cable_ampacity_a"]["value"] == 132
    assert "instalación en aire libre" in battery_attrs["cable_ampacity_a"]["provenance"]["note"].lower()


def test_electrical_material_families_have_specific_vector_illustrations():
    expected_markers = {
        "inverter": "DC / AC",
        "energy_controller": "EMS · LOAD",
        "cable": "CABLE DC",
        "dc_fuse": "DC FUSE",
        "circuit_breaker": "MCB · AC/DC",
        "disconnect_switch": "BATTERY ISOLATOR",
        "busbar": "DC BUSBAR",
        "distribution_board": "DIN ENCLOSURE",
        "bms": "BMS",
        "combiner_box": "PV STRING COMBINER",
        "spd": "SPD",
        "rcd": "RCD",
        "connector": "PV CONNECTOR",
        "terminal_block": "RING LUG",
        "protective_earth_bar": "PE BAR",
        "grounding_conductor": "PROTECTIVE EARTH",
        "protective_bonding_kit": "EQUIPOTENTIAL BONDING",
        "earth_electrode": "EARTH ELECTRODE",
        "electrical_load": "AC LOAD",
        "dc_meter": "DC V / A / W",
        "irradiance_sensor": "POA IRRADIANCE",
        "temperature_sensor": "TEMPERATURE PROBE",
        "current_transformer": "CT",
        "transformer": "AC TRANSFORMER",
        "ac_motor": "AC MOTOR",
        "pump": "PUMP",
    }
    for component_type, marker in expected_markers.items():
        drawing = inverse_design._component_illustration_svg(component_type)
        assert "<svg" in drawing
        assert "</svg>" in drawing
        assert marker in drawing
        assert "COMPONENTE ELÉCTRICO" not in drawing



def test_component_candidates_cannot_cross_wire_circuit_roles():
    pv_cable = {"component_type_id": "cable", "applicable_slots": ["pv_cabling"]}
    battery_cable = {"component_type_id": "cable", "applicable_slots": ["battery_dc_cabling"]}
    unscoped_cable = {"component_type_id": "cable"}
    breaker = {"component_type_id": "circuit_breaker", "applicable_slots": ["battery_main_breaker"]}

    assert inverse_design._component_matches_role(pv_cable, component_type="cable", slot_id="pv_cabling")
    assert not inverse_design._component_matches_role(pv_cable, component_type="cable", slot_id="battery_dc_cabling")
    assert inverse_design._component_matches_role(battery_cable, component_type="cable", slot_id="battery_dc_cabling")
    assert not inverse_design._component_matches_role(unscoped_cable, component_type="cable", slot_id="ac_cabling")
    assert inverse_design._component_matches_role(breaker, component_type="circuit_breaker", slot_id="battery_main_breaker")
    assert not inverse_design._component_matches_role(breaker, component_type="circuit_breaker", slot_id="circuit_breaker")



def test_reference_bom_quantity_migration_updates_old_defaults_once_and_preserves_custom_choices(monkeypatch):
    state = {"ese_components": {}, "ese_project": {}}
    monkeypatch.setattr(inverse_design, "st", SimpleNamespace(session_state=state))
    inverse_design._seed_reference_case()

    # Simulate a prior deployed session with old default quantities and a user-owned
    # component/quantity on another slot.
    state["inverse_component_quantities"].update({
        "pv_cabling": 1,
        "battery_dc_cabling": 1,
        "dc_busbar": 1,
        "ac_cabling": 1,
        "battery_bank": 3,
    })
    state["ese_components"]["USER:PV"] = {
        "component_id": "USER:PV",
        "component_type_id": "pv_module",
        "category": "pv_module",
        "manufacturer": "User",
        "model": "Custom PV",
        "quantity": 1,
        "attributes": [],
    }
    state["inverse-anchor-pv_module"] = "USER:PV"
    state.pop("inverse_reference_bom_version", None)

    inverse_design._seed_reference_case()

    quantities = state["inverse_component_quantities"]
    assert quantities["pv_cabling"] == 2
    assert quantities["battery_dc_cabling"] == 2
    assert quantities["dc_busbar"] == 2
    assert quantities["ac_cabling"] == 2
    assert quantities["battery_bank"] == 3
    assert state["inverse-anchor-pv_module"] == "USER:PV"
    assert state["inverse_reference_bom_version"] == 3

    quantities["pv_cabling"] = 1  # A subsequent manual edit is no longer overwritten.
    inverse_design._seed_reference_case()
    assert quantities["pv_cabling"] == 1


def test_ac_and_dc_drawings_are_distinct_for_cables_and_breakers():
    ac_cable = inverse_design._component_illustration_svg("cable", slot_id="ac_cabling")
    pv_cable = inverse_design._component_illustration_svg("cable", slot_id="pv_cabling")
    ac_breaker = inverse_design._component_illustration_svg("circuit_breaker", slot_id="circuit_breaker")
    dc_breaker = inverse_design._component_illustration_svg("circuit_breaker", slot_id="battery_main_breaker")

    assert "AC CONDUCTORS" in ac_cable
    assert "BROWN" in ac_cable and "BLUE" in ac_cable
    assert "CABLE DC" in pv_cable
    assert "AC MCB" in ac_breaker
    assert "DC MCB" in dc_breaker



def test_legacy_undersized_pe_candidate_is_retired_when_reference_bom_is_seeded(monkeypatch):
    legacy = {
        "component_id": "NG165:PE-CABLE-CAND-001",
        "asset_id": "PE-CABLE-CAND-001",
        "manufacturer": "RHONA",
        "model": "H07V-K 1.5 mm²",
        "component_type_id": "grounding_conductor",
        "selection_status": "CANDIDATE_HOLD",
        "record_status": "REGISTERED_UNVERIFIED",
        "attributes": [{"name": "conductor_cross_section_mm2", "value": 1.5, "unit": "mm²"}],
    }
    state = {
        "ese_components": {"NG165:PE-CABLE-CAND-001": legacy},
        "ese_project": {},
    }
    monkeypatch.setattr(inverse_design, "st", SimpleNamespace(session_state=state))

    inverse_design._seed_reference_case()

    retired = state["ese_components"]["NG165:PE-CABLE-CAND-001"]
    assert retired["selection_status"] == "REJECTED"
    assert retired["record_status"] == "RETIRED_FROM_REFERENCE_BASELINE"
    assert retired["engineering_approval_status"] == "REJECTED"
    assert "4 mm²" in retired["description"]
    assert state["inverse-anchor-grounding_conductor"] == "NG165:PE-CABLE-001"
