from energy_engine.datasheet_parser.generic_attributes import (
    GenericAttributeExtractor,
)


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
