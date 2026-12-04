import pytest

from energy_engine.datasheet_parser.pv_parameters import PVParameterExtractor


@pytest.mark.parametrize(
    ("line", "canonical_name", "expected_value", "expected_unit"),
    [
        ("Maximum power (Pmax): 165 W", "pv.maximum_power", 165.0, "W"),
        ("Open-circuit voltage (Voc): 22.8 V", "pv.open_circuit_voltage", 22.8, "V"),
        ("Short-circuit current (Isc): 9.20 A", "pv.short_circuit_current", 9.2, "A"),
        ("Voltage at maximum power (Vmp): 18.5 V", "pv.maximum_power_voltage", 18.5, "V"),
        ("Current at maximum power (Imp): 8.92 A", "pv.maximum_power_current", 8.92, "A"),
        ("Pmax (W): 0.165 kW", "pv.maximum_power", 165.0, "W"),
    ],
)
def test_extracts_pv_candidates_with_si_units(
    line: str,
    canonical_name: str,
    expected_value: float,
    expected_unit: str,
) -> None:
    pages = [{"page_number": 2, "text": line, "requires_ocr": False}]

    candidates = PVParameterExtractor().extract(pages, "panel.pdf")

    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.canonical_name == canonical_name
    assert candidate.value == pytest.approx(expected_value)
    assert candidate.unit == expected_unit
    assert candidate.provenance.page_number == 2
    assert candidate.provenance.source_file == "panel.pdf"
    assert candidate.verification_status == "UNVERIFIED_CANDIDATE"
    assert candidate.evidence_text == line


def test_normalizes_temperature_coefficient_to_inverse_kelvin() -> None:
    pages = [
        {
            "page_number": 3,
            "text": "Temperature coefficient of Voc: -0.30 %/°C",
            "requires_ocr": False,
        }
    ]

    candidates = PVParameterExtractor().extract(pages, "panel.pdf")

    assert len(candidates) == 1
    assert candidates[0].canonical_name == "pv.voc_temperature_coefficient"
    assert candidates[0].value == pytest.approx(-0.003)
    assert candidates[0].unit == "1/K"
    assert candidates[0].original_value == "-0.30 %/°C"


def test_preserves_stc_condition_when_explicitly_present() -> None:
    pages = [
        {
            "page_number": 1,
            "text": "Pmax (STC): 165 W",
            "requires_ocr": False,
        }
    ]

    candidates = PVParameterExtractor().extract(pages, "panel.pdf")

    assert candidates[0].reference_condition == "STC"


def test_does_not_guess_missing_unit_or_read_irradiance_as_power() -> None:
    pages = [
        {
            "page_number": 1,
            "text": "Pmax 165\nPmax: 165 @ 1000 W/m2",
            "requires_ocr": False,
        }
    ]

    candidates = PVParameterExtractor().extract(pages, "panel.pdf")

    assert candidates == []


def test_keeps_same_parameter_occurrences_as_separate_candidates() -> None:
    pages = [
        {
            "page_number": 1,
            "text": "Pmax (STC): 165 W\nPmax (NOCT): 120 W",
            "requires_ocr": False,
        }
    ]

    candidates = PVParameterExtractor().extract(pages, "panel.pdf")

    assert len(candidates) == 2
    assert [candidate.reference_condition for candidate in candidates] == [
        "STC",
        "NOCT",
    ]


def test_extracts_attributes_from_detected_multimodel_table():
    pages = [{
        "page_number": 1,
        "unit_label": "Page 1",
        "text": "Technical specifications CSUN165-36M",
        "tables": [{
            "table_number": 1,
            "table_name": "Page 1 table 1",
            "rows": [
                ["Specification", "CSUN165-36M"],
                ["Maximum power (Pmax)", "165 W"],
                ["Open-circuit voltage (Voc)", "22.5 V"],
            ],
        }],
        "requires_ocr": False,
    }]

    candidates = PVParameterExtractor().extract(pages, "module-datasheet.pdf")
    by_name = {candidate.canonical_name: candidate for candidate in candidates}

    assert by_name["pv.maximum_power"].value == pytest.approx(165.0)
    assert by_name["pv.maximum_power"].unit == "W"
    assert by_name["pv.open_circuit_voltage"].value == pytest.approx(22.5)
    assert by_name["pv.open_circuit_voltage"].unit == "V"
    assert by_name["pv.maximum_power"].provenance.table_number == 1
    assert by_name["pv.maximum_power"].provenance.row_index == 2
    assert by_name["pv.maximum_power"].provenance.column_header == "CSUN165-36M"
    assert by_name["pv.maximum_power"].verification_status == "UNVERIFIED_CANDIDATE"



def test_extracts_unambiguous_single_product_table_without_model_number():
    pages = [{
        "page_number": 1,
        "unit_label": "Page 1",
        "text": "Ficha técnica de módulo fotovoltaico",
        "tables": [{
            "table_number": 1,
            "table_name": "Especificaciones",
            "rows": [
                ["Parámetro", "Valor"],
                ["Potencia pico (Pmax)", "165 Wp"],
                ["Tensión de circuito abierto (Voc)", "22.5 V"],
            ],
        }],
        "requires_ocr": False,
    }]

    candidates = PVParameterExtractor().extract(pages, "red-solar-165w-ficha.pdf")
    by_name = {candidate.canonical_name: candidate for candidate in candidates}

    assert by_name["pv.maximum_power"].value == pytest.approx(165.0)
    assert by_name["pv.maximum_power"].unit == "W"
    assert by_name["pv.maximum_power"].component_model is None
    assert (
        by_name["pv.maximum_power"].provenance.column_header
        == "Unlabelled single-product value column"
    )
    assert by_name["pv.open_circuit_voltage"].value == pytest.approx(22.5)


def test_does_not_guess_unidentified_multimodel_table_columns():
    pages = [{
        "page_number": 1,
        "unit_label": "Page 1",
        "text": "Tabla comparativa",
        "tables": [{
            "table_number": 1,
            "table_name": "Comparativa",
            "rows": [
                ["Parámetro", "Modelo A", "Modelo B"],
                ["Potencia máxima (Pmax)", "165 W", "200 W"],
                ["Tensión de circuito abierto (Voc)", "22.5 V", "24.0 V"],
            ],
        }],
        "requires_ocr": False,
    }]

    candidates = PVParameterExtractor().extract(pages, "comparison.pdf")
    assert candidates == []


def test_extracts_spanish_peak_power_label_and_wp_unit():
    pages = [{
        "page_number": 1,
        "text": "Potencia pico: 165 Wp",
        "tables": [],
        "requires_ocr": False,
    }]

    candidates = PVParameterExtractor().extract(pages, "module.pdf")

    assert len(candidates) == 1
    assert candidates[0].canonical_name == "pv.maximum_power"
    assert candidates[0].value == pytest.approx(165.0)
    assert candidates[0].unit == "W"



def test_normalizes_kilowatt_peak_from_row_label_unit():
    pages = [{
        "page_number": 1,
        "unit_label": "Page 1",
        "text": "Single product specifications",
        "tables": [{
            "table_number": 1,
            "table_name": "Specifications",
            "rows": [
                ["Parámetro", "Valor"],
                ["Potencia pico (kWp)", "0.165"],
            ],
        }],
        "requires_ocr": False,
    }]

    candidates = PVParameterExtractor().extract(pages, "module.pdf")

    assert len(candidates) == 1
    assert candidates[0].canonical_name == "pv.maximum_power"
    assert candidates[0].value == pytest.approx(165.0)
    assert candidates[0].unit == "W"
    assert candidates[0].unit_basis == "explicit_row_label_unit"



def test_extracts_red_solar_csun165_36m_from_real_three_variant_datasheet_table():
    pages = [{
        "page_number": 1,
        "unit_label": "Page 1",
        "text": (
            "RED SOLAR CSUN100-36M CSUN165-36M CSUN200-60M "
            "Ficha técnica testeada según STC, AM 1.5, 1000W/m2, 25ºC."
        ),
        "tables": [{
            "table_number": 1,
            "table_name": "Page 1 table 1",
            "rows": [
                ["Especificaciones", None, None, None],
                ["Modelo", "CSUN\n100-36M", "CSUN\n165-36M", "CSUN\n200-60M"],
                ["Potencia máxima (Pmax)", "100", "165", "200"],
                ["Tolerancia (%)", "±3", None, None],
                ["Tensión de corriente máx. (Imp)", "5.45", "8.71", "6.59"],
                ["Tensión de potencia máx. (Vmp)", "18.35", "18.95", "30.35"],
                ["Corriente de cortocircuito (Isc)", "5.85", "9.15", "6.85"],
                ["Tensión de circuito abierto (Voc)", "22.05", "22.35", "37.75"],
                ["Peso (Kg)", "10,5", "12.5", "16.5"],
                ["Dimensiones (mm)", "1020x670x30", "1480x670x35", "1250x992x40"],
                ["Máxima tensión del sistema (V)", "1000V", None, None],
                ["Tecnología de célula", "Monocristalino", None, None],
                ["Resistencia al fuego", "Class C", None, None],
                ["Fusible (A)", "15", None, None],
            ],
        }],
        "requires_ocr": False,
    }]

    extractor = PVParameterExtractor()
    available_models = extractor.find_models(pages)

    assert available_models == [
        "CSUN100-36M",
        "CSUN165-36M",
        "CSUN200-60M",
    ]

    candidates = extractor.extract(
        pages,
        "Red-solar-165W-ficha.pdf",
        target_model="CSUN165-36M",
    )
    by_name = {candidate.canonical_name: candidate for candidate in candidates}

    assert len(candidates) == 12
    assert by_name["pv.maximum_power"].value == pytest.approx(165.0)
    assert by_name["pv.maximum_power"].unit == "W"
    assert by_name["pv.maximum_power_voltage"].value == pytest.approx(18.95)
    assert by_name["pv.maximum_power_current"].value == pytest.approx(8.71)
    assert by_name["pv.short_circuit_current"].value == pytest.approx(9.15)
    assert by_name["pv.open_circuit_voltage"].value == pytest.approx(22.35)
    assert by_name["pv.power_tolerance"].value == pytest.approx(3.0)
    assert by_name["pv.weight"].value == pytest.approx(12.5)
    assert by_name["pv.dimensions"].value == "1480x670x35"
    assert by_name["pv.maximum_system_voltage"].value == pytest.approx(1000.0)
    assert by_name["pv.cell_technology"].value == "Monocristalino"
    assert by_name["pv.fire_class"].value == "Class C"
    assert by_name["pv.maximum_series_fuse"].value == pytest.approx(15.0)

    for candidate in candidates:
        assert candidate.component_model == "CSUN165-36M"
        assert candidate.verification_status == "UNVERIFIED_CANDIDATE"
        assert candidate.provenance.page_number == 1


def test_does_not_select_between_red_solar_variants_without_user_choice():
    pages = [{
        "page_number": 1,
        "unit_label": "Page 1",
        "text": "CSUN100-36M CSUN165-36M CSUN200-60M",
        "tables": [{
            "table_number": 1,
            "table_name": "Page 1 table 1",
            "rows": [
                ["Modelo", "CSUN\n100-36M", "CSUN\n165-36M", "CSUN\n200-60M"],
                ["Potencia máxima (Pmax)", "100", "165", "200"],
            ],
        }],
        "requires_ocr": False,
    }]

    candidates = PVParameterExtractor().extract(
        pages,
        "Red-solar-165W-ficha.pdf",
    )

    assert candidates == []
