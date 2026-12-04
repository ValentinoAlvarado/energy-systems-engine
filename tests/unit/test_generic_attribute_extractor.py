from energy_engine.datasheet_parser.generic_attributes import (
    GenericAttributeExtractor,
    model_matches,
    _match_attribute,
    _parse_attribute_value,
    _extract_unit,
)
from energy_engine.catalog.registry import get_component_attributes


def test_extracts_mppt_attributes_and_normalizes_units_from_table():
    pages = [
        {
            "page_number": 2,
            "unit_label": "Electrical specifications",
            "text": "MPPT controller electrical specifications",
            "tables": [
                {
                    "table_number": 1,
                    "table_name": "Electrical characteristics",
                    "rows": [
                        ["Parameter", "Value"],
                        ["Maximum PV input voltage", "150 V"],
                        ["Maximum charge current", "30 A"],
                        ["Rated power", "1.2 kW"],
                    ],
                }
            ],
        }
    ]

    candidates = GenericAttributeExtractor().extract(
        pages=pages,
        component_type_id="mppt_controller",
        source_file="mppt-datasheet.pdf",
    )
    by_id = {item["attribute_id"]: item for item in candidates}

    assert by_id["pv_input_voltage_max_v"]["value"] == 150.0
    assert by_id["charge_current_max_a"]["value"] == 30.0
    assert by_id["rated_power_w"]["value"] == 1200.0
    assert by_id["rated_power_w"]["unit"] == "W"
    assert by_id["rated_power_w"]["provenance"]["page_number"] == 2
    assert by_id["rated_power_w"]["verification_status"] == "UNVERIFIED_CANDIDATE"


def test_selects_explicit_model_column_and_does_not_mix_variants():
    pages = [
        {
            "page_number": 1,
            "unit_label": "Specification",
            "text": "MPPT-X30 MPPT-X40",
            "tables": [
                {
                    "table_number": 1,
                    "table_name": "Models",
                    "rows": [
                        ["Model", "MPPT-X30", "MPPT-X40"],
                        ["Maximum PV input voltage", "150 V", "200 V"],
                        ["Maximum charge current", "30 A", "40 A"],
                    ],
                }
            ],
        }
    ]

    candidates = GenericAttributeExtractor().extract(
        pages=pages,
        component_type_id="mppt_controller",
        source_file="mppt-datasheet.pdf",
        target_model="MPPT-X40",
    )
    by_id = {item["attribute_id"]: item for item in candidates}

    assert by_id["pv_input_voltage_max_v"]["value"] == 200.0
    assert by_id["charge_current_max_a"]["value"] == 40.0
    assert by_id["pv_input_voltage_max_v"]["provenance"]["column_index"] == 3


def test_does_not_guess_between_model_columns_without_selection():
    pages = [
        {
            "page_number": 1,
            "text": "MPPT-X30 MPPT-X40",
            "tables": [
                {
                    "table_number": 1,
                    "table_name": "Models",
                    "rows": [
                        ["Model", "MPPT-X30", "MPPT-X40"],
                        ["Maximum PV input voltage", "150 V", "200 V"],
                    ],
                }
            ],
        }
    ]

    candidates = GenericAttributeExtractor().extract(
        pages=pages,
        component_type_id="mppt_controller",
        source_file="mppt-datasheet.pdf",
    )

    assert candidates == []


def test_extracts_inverter_ac_output_and_efficiency():
    pages = [
        {
            "page_number": 1,
            "text": "Inverter specifications",
            "tables": [
                {
                    "table_number": 1,
                    "table_name": "Output",
                    "rows": [
                        ["Parameter", "Value"],
                        ["Rated AC output power", "5 kW"],
                        ["Maximum efficiency", "97.5 %"],
                        ["Nominal AC voltage", "230 V"],
                    ],
                }
            ],
        }
    ]

    candidates = GenericAttributeExtractor().extract(
        pages=pages,
        component_type_id="inverter",
        source_file="inverter.pdf",
    )
    by_id = {item["attribute_id"]: item for item in candidates}

    assert by_id["ac_output_power_w"]["value"] == 5000.0
    assert by_id["conversion_efficiency_pct"]["value"] == 97.5
    assert by_id["ac_voltage_v"]["value"] == 230.0



def test_generic_aliases_match_and_parse_mppt_voltage_row():
    attributes = get_component_attributes("mppt_controller")
    target = next(
        item for item in attributes
        if item["id"] == "pv_input_voltage_max_v"
    )

    matched = _match_attribute("Maximum PV input voltage", attributes)
    assert matched is not None, target
    assert matched["id"] == "pv_input_voltage_max_v"

    parsed = _parse_attribute_value(
        "150 V",
        "Maximum PV input voltage",
        target,
    )
    assert parsed == (150.0, "V", "explicit_cell_or_label_unit")



def test_epever_xtra_datasheet_extracts_selected_xtra2210n_xds2_values():
    pages = [
        {
            "page_number": 2,
            "text": (
                "XTRA-N Series Technical Specifications\n"
                "Advanced MPPT technology and ultra-fast tracking speed is up to 99.5 % guaranteed\n"
                "Maximum DC/DC transfer efficiency is as high as 98 %, full load transfer efficiency is up to 97.4 %\n"
                "Dustproof and waterproof design with IP32 protection class\n"
                "Isolated RS485 communication port with 5V/200mA protected output, with standard Modbus protocol"
            ),
            "tables": [
                {
                    "table_number": 1,
                    "table_name": "Electrical specifications",
                    "rows": [
                        [
                            "Item",
                            "XTRA 1206N",
                            "XTRA 2206N",
                            "XTRA 1210N",
                            "XTRA 2210N",
                            "XTRA 3210N",
                        ],
                        [
                            "Rated Charge Current",
                            "10A",
                            "20A",
                            "10A",
                            "20A",
                            "30A",
                        ],
                        [
                            "Rated Discharge Current",
                            "10A",
                            "20A",
                            "10A",
                            "20A",
                            "30A",
                        ],
                        [
                            "System Nominal Voltage",
                            None,
                            None,
                            None,
                            "12/24VDC Auto",
                            None,
                        ],
                        [
                            "Battery Voltage Range",
                            None,
                            None,
                            None,
                            "8~32V",
                            None,
                        ],
                        [
                            "Max. PV Open Circuit Voltage",
                            None,
                            None,
                            None,
                            "100V\n92V",
                            None,
                        ],
                        [
                            "MPPT Voltage Range",
                            None,
                            None,
                            None,
                            "(Battery voltage +2V)~72V",
                            None,
                        ],
                        [
                            "Max. PV Input Power (W/V)",
                            None,
                            None,
                            None,
                            "260/12 520/24",
                            None,
                        ],
                        [
                            "Self-consumption",
                            None,
                            None,
                            None,
                            "≤35mA(12V) ≤22mA(24V)",
                            None,
                        ],
                        [
                            "Discharge circuit voltage drop",
                            None,
                            None,
                            None,
                            "≤0.23V",
                            None,
                        ],
                        [
                            "RS485 interface",
                            None,
                            None,
                            None,
                            "5VDC/200mA (RJ45)",
                            None,
                        ],
                        [
                            "LCD backlight time",
                            None,
                            None,
                            None,
                            "60S (Default)",
                            None,
                        ],
                        [
                            "Enclosure",
                            None,
                            None,
                            None,
                            "IP33",
                            None,
                        ],
                        [
                            "Pollution degree",
                            None,
                            None,
                            None,
                            "PD2",
                            None,
                        ],
                        [
                            "Working environment temperature",
                            None,
                            None,
                            None,
                            "-25°C~+50°C (LCD); -30°C~+50°C (No LCD)",
                            None,
                        ],
                        [
                            "Relative humidity",
                            None,
                            None,
                            None,
                            "≤95%, N.C.",
                            None,
                        ],
                    ],
                }
            ],
        },
        {
            "page_number": 3,
            "text": "Mechanical specifications",
            "tables": [
                {
                    "table_number": 1,
                    "table_name": "Mechanical specifications",
                    "rows": [
                        [
                            "Item",
                            "XTRA 1206N XTRA 1210N",
                            "XTRA 2206N XTRA 2210N",
                            "XTRA 3210N",
                        ],
                        [
                            "Dimension(mm)",
                            "175×143×48",
                            "217×158×56.5",
                            "230×165×63",
                        ],
                        [
                            "Mounting dimension(mm)",
                            "120×134",
                            "160×149",
                            "173×156",
                        ],
                        [
                            "Mounting hole size",
                            "5mm",
                            "5mm",
                            "5mm",
                        ],
                        [
                            "Terminal",
                            "12AWG(4mm2)",
                            "6AWG(16mm2)",
                            "6AWG(16mm2)",
                        ],
                        [
                            "Recommended cable",
                            "12AWG(4mm2)",
                            "10AWG(6mm2)",
                            "8AWG(10mm2)",
                        ],
                        [
                            "Weight",
                            "0.57kg",
                            "0.96kg",
                            "1.31kg",
                        ],
                        [
                            "Storage temp. range",
                            "-20°C~+70°C",
                        ],
                        [
                            "Safety",
                            "EN/IEC62109-1",
                        ],
                        [
                            "EMC(Emission immunity)",
                            "EN61000-6-3/EN61000-6-1",
                        ],
                        [
                            "FCC",
                            "47 CFR Part 15, Subpart B",
                        ],
                        [
                            "Performance &function",
                            "IEC62509",
                        ],
                        [
                            "ROHS",
                            "IEC62321-3-1",
                        ],
                    ],
                }
            ],
        },
    ]

    extractor = GenericAttributeExtractor()
    assert "XTRA2210N" in extractor.find_models(pages)
    assert model_matches("XTRA2210N-XDS2", "XTRA 2210N")
    assert model_matches("XTRA2210N-XDS2", "XTRA 2206N XTRA 2210N")
    assert not model_matches("XTR-2210N", "XTRA 2210N")

    candidates = extractor.extract(
        pages=pages,
        component_type_id="mppt_controller",
        source_file="EPEVER-Datasheet-XTRA.pdf",
        target_model="XTRA2210N-XDS2",
    )
    by_id = {}
    for item in candidates:
        by_id.setdefault(item["attribute_id"], []).append(item)

    assert by_id["charge_current_max_a"][0]["value"] == 20.0
    assert by_id["rated_discharge_current_a"][0]["value"] == 20.0
    assert by_id["system_nominal_voltage_options"][0]["value"] == "12/24VDC Auto"
    assert by_id["battery_voltage_range_min_v"][0]["value"] == 8.0
    assert by_id["battery_voltage_range_max_v"][0]["value"] == 32.0
    assert by_id["pv_input_voltage_max_v"][0]["value"] == 100.0
    assert by_id["pv_input_voltage_max_v_at_25c"][0]["value"] == 92.0
    assert by_id["mppt_voltage_min_battery_offset_v"][0]["value"] == 2.0
    assert by_id["mppt_voltage_max_v"][0]["value"] == 72.0
    assert by_id["max_pv_input_power_by_battery_voltage"][0]["value"] == "260/12 520/24"
    assert by_id["self_consumption_by_system_voltage"][0]["value"] == "≤35mA(12V) ≤22mA(24V)"
    assert by_id["discharge_circuit_voltage_drop_max_v"][0]["value"] == 0.23
    assert by_id["rs485_interface_specification"][0]["value"] == "5VDC/200mA (RJ45)"
    assert by_id["rs485_aux_output_voltage_v"][0]["value"] == 5.0
    assert by_id["rs485_aux_output_current_ma"][0]["value"] == 200.0
    assert by_id["lcd_backlight_time_s"][0]["value"] == 60.0

    assert by_id["mppt_tracking_efficiency_pct"][0]["value"] == 99.5
    assert by_id["max_dc_dc_transfer_efficiency_pct"][0]["value"] == 98.0
    assert by_id["full_load_transfer_efficiency_pct"][0]["value"] == 97.4
    assert {item["value"] for item in by_id["ingress_protection_ip"]} == {
        "IP32",
        "IP33",
    }
    assert any(
        item["provenance"].get("extraction_method") == "catalog_label_pdf_text"
        for item in by_id["ingress_protection_ip"]
    )

    assert by_id["dimensions_mm"][0]["value"] == "217×158×56.5"
    assert by_id["mounting_dimensions_mm"][0]["value"] == "160×149"
    assert by_id["mounting_hole_diameter_mm"][0]["value"] == 5.0
    assert by_id["terminal_specification"][0]["value"] == "6AWG(16mm2)"
    assert by_id["recommended_cable_specification"][0]["value"] == "10AWG(6mm2)"
    assert by_id["weight_kg"][0]["value"] == 0.96
    assert by_id["working_environment_temperature_range_by_display"][0]["value"] == (
        "-25°C~+50°C (LCD); -30°C~+50°C (No LCD)"
    )
    assert by_id["relative_humidity_max_pct"][0]["value"] == 95.0
    assert by_id["pollution_degree"][0]["value"] == "PD2"
    assert by_id["safety_certification"][0]["value"] == "EN/IEC62109-1"
    assert by_id["emc_standard"][0]["value"] == "EN61000-6-3/EN61000-6-1"
    assert by_id["fcc_certification"][0]["value"] == "47 CFR Part 15, Subpart B"
    assert by_id["performance_standard"][0]["value"] == "IEC62509"
    assert by_id["rohs_standard"][0]["value"] == "IEC62321-3-1"


def test_epever_model_suffix_is_removed_only_for_column_matching():
    assert model_matches("XTRA2210N-XDS2", "XTRA 2210N")
    assert model_matches("XTRA2210N-XDB1", "XTRA 2210N")
    assert not model_matches("XTRA2210N1-XDS2", "XTRA 2210N")
    assert not model_matches("XTR-2210N", "XTRA 2210N")


def test_range_parser_keeps_temperature_storage_endpoints_separate():
    pages = [
        {
            "page_number": 1,
            "text": "Controller specifications",
            "tables": [
                {
                    "table_number": 1,
                    "table_name": "Environment",
                    "rows": [
                        ["Storage temp. range", "-20°C~+70°C"],
                    ],
                }
            ],
        }
    ]

    candidates = GenericAttributeExtractor().extract(
        pages=pages,
        component_type_id="mppt_controller",
        source_file="controller.pdf",
        target_model="XTRA2210N-XDS2",
    )
    by_id = {item["attribute_id"]: item for item in candidates}

    assert by_id["storage_temperature_min_c"]["value"] == -20.0
    assert by_id["storage_temperature_max_c"]["value"] == 70.0



def test_unit_parser_recognizes_units_adjacent_to_numeric_values():
    assert _extract_unit("-20°C") == "°C"
    assert _extract_unit("1000mV") == "mV"
    assert _extract_unit("200mA") == "mA"
    assert _extract_unit("0.96kg") == "kg"



def test_short_standard_acronym_labels_match_component_attributes():
    attributes = get_component_attributes("mppt_controller")

    fcc = _match_attribute("FCC", attributes)
    emc = _match_attribute("EMC(Emission immunity)", attributes)

    assert fcc is not None and fcc["id"] == "fcc_certification"
    assert emc is not None and emc["id"] == "emc_standard"
