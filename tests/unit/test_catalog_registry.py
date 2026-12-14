from energy_engine.catalog.registry import (
    get_attribute,
    get_attributes,
    get_component_attributes,
    get_component_types,
    get_formulas,
    validate_catalogs,
)


def test_all_component_and_formula_references_resolve():
    assert validate_catalogs() == []


def test_catalog_registers_solar_system_component_families():
    types = get_component_types()
    ids = {item["id"] for item in types}

    assert len(types) >= 25
    assert {
        "pv_module",
        "mppt_controller",
        "inverter",
        "hybrid_inverter",
        "battery",
        "bms",
        "cable",
        "dc_fuse",
        "circuit_breaker",
        "spd",
        "ac_meter",
        "irradiance_sensor",
        "ac_motor",
        "pump",
        "busbar",
        "transformer",
        "battery_rack",
        "pwm_charge_controller",
        "distribution_board",
        "current_transformer",
        "industrial_iot_gateway",
        "earth_electrode",
    }.issubset(ids)
    assert "pv_forecast_model" not in ids


def test_component_attribute_set_is_family_specific():
    module_attributes = {
        item["id"] for item in get_component_attributes("pv_module")
    }
    inverter_attributes = {
        item["id"] for item in get_component_attributes("inverter")
    }
    cable_attributes = {
        item["id"] for item in get_component_attributes("cable")
    }

    assert "voc_v" in module_attributes
    assert "dc_input_voltage_max_v" in inverter_attributes
    assert "conductor_cross_section_mm2" in cable_attributes
    assert "conductor_cross_section_mm2" not in module_attributes

    fuse_attributes = {item["id"] for item in get_component_attributes("dc_fuse")}
    isolator_attributes = {item["id"] for item in get_component_attributes("disconnect_switch")}
    electrode_attributes = {item["id"] for item in get_component_attributes("earth_electrode")}
    assert {"device_current_type", "fuse_category", "fuse_pre_arcing_i2t_a2s", "fuse_total_clearing_i2t_a2s"}.issubset(fuse_attributes)
    assert {"device_current_type", "utilization_category"}.issubset(isolator_attributes)
    assert {"earth_electrode_type", "earth_electrode_material", "earth_electrode_length_m"}.issubset(electrode_attributes)
    assert "earth_electrode_resistance_ohm" not in electrode_attributes


def test_formula_catalog_exposes_component_and_attribute_dependencies():
    formulas = get_formulas()
    formula_ids = {item["id"] for item in formulas}
    input_ids = {
        attribute_id
        for formula in formulas
        for attribute_id in formula["inputs"]
    }

    assert "EQ-PV-001" in formula_ids
    assert "EQ-HYD-001" not in formula_ids
    assert "EQ-WIND-001" not in formula_ids
    assert "EQ-GEN-001" not in formula_ids
    assert "EQ-ECON-001" in formula_ids
    assert {"vmp_v", "imp_a", "series_module_count", "parallel_string_count", "pv_loss_factor"}.issubset(
        input_ids
    )
    assert "water_flow_m3_s" not in input_ids
    assert len(get_attributes()) >= 140


def test_attribute_catalog_preserves_physical_dimension_and_unit():
    voc = get_attribute("voc_v")

    assert voc is not None
    assert voc["unit"] == "V"
    assert voc["dimension"] == "voltage"



def test_pv_parser_aliases_resolve_to_universal_attribute_definitions():
    pmax = get_attribute("pv.maximum_power")
    voc = get_attribute("pv.open_circuit_voltage")
    tolerance = get_attribute("pv.power_tolerance")

    assert pmax is not None and pmax["id"] == "maximum_power_w"
    assert voc is not None and voc["id"] == "voc_v"
    assert tolerance is not None and tolerance["id"] == "power_tolerance_pct"



def test_material_families_expose_engineering_attributes():
    assert {"wire_gauge_awg", "recommended_cable_specification", "operating_temperature_min_c"} <= {
        item["id"] for item in get_component_attributes("cable")
    }
    assert "bms_integrated" in {item["id"] for item in get_component_attributes("battery")}
    assert {"fuse_holder_required", "fuse_holder_model"} <= {
        item["id"] for item in get_component_attributes("dc_fuse")
    }
    assert {"terminal_stud_diameter_mm", "peak_current_a", "peak_duration_s"} <= {
        item["id"] for item in get_component_attributes("disconnect_switch")
    }
    assert "device_current_type" in {item["id"] for item in get_component_attributes("circuit_breaker")}
    assert "terminal_count" in {item["id"] for item in get_component_attributes("busbar")}
    assert {"module_count", "ik_rating"} <= {
        item["id"] for item in get_component_attributes("distribution_board")
    }
