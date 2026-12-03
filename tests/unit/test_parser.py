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
    pages = [{"page_number": 2, "text": line, "tables": [], "requires_ocr": False}]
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
    pages = [{
        "page_number": 3,
        "text": "Temperature coefficient of Voc: -0.30 %/°C",
        "tables": [],
        "requires_ocr": False,
    }]
    candidates = PVParameterExtractor().extract(pages, "panel.pdf")

    assert len(candidates) == 1
    assert candidates[0].canonical_name == "pv.voc_temperature_coefficient"
    assert candidates[0].value == pytest.approx(-0.003)
    assert candidates[0].unit == "1/K"
    assert candidates[0].original_value == "-0.30 %/°C"


def test_preserves_stc_condition_when_explicitly_present() -> None:
    pages = [{
        "page_number": 1,
        "text": "Pmax (STC): 165 W",
        "tables": [],
        "requires_ocr": False,
    }]
    candidates = PVParameterExtractor().extract(pages, "panel.pdf")

    assert candidates[0].reference_condition == "STC"


def test_does_not_guess_missing_unit_or_read_irradiance_as_power() -> None:
    pages = [{
        "page_number": 1,
        "text": "Pmax 165\nPmax: 165 @ 1000 W/m2",
        "tables": [],
        "requires_ocr": False,
    }]
    candidates = PVParameterExtractor().extract(pages, "panel.pdf")
    assert candidates == []


def test_keeps_same_parameter_occurrences_as_separate_candidates() -> None:
    pages = [{
        "page_number": 1,
        "text": "Pmax (STC): 165 W\nPmax (NOCT): 120 W",
        "tables": [],
        "requires_ocr": False,
    }]
    candidates = PVParameterExtractor().extract(pages, "panel.pdf")

    assert len(candidates) == 2
    assert [candidate.reference_condition for candidate in candidates] == ["STC", "NOCT"]


def test_selects_only_requested_model_column_from_multimodel_table():
    pages = [{
        "page_number": 1,
        "unit_label": "Page 1",
        "text": "Ficha técnica STC 1000 W/m2 25 °C",
        "tables": [{
            "table_number": 1,
            "table_name": "Model specifications",
            "rows": [
                ["Especificaciones", "CSUN100-36M", "CSUN165-36M", "CSUN200-60M"],
                ["Potencia máxima (Pmax)", "100", "165", "200"],
                ["Tensión de corriente máx. (Imp)", "5.45", "8.71", "6.59"],
                ["Tensión de potencia máx. (Vmp)", "18.35", "18.95", "30.35"],
                ["Corriente de cortocircuito (Isc)", "5.85", "9.15", "6.85"],
                ["Tensión de circuito abierto (Voc)", "22.05", "22.35", "37.75"],
                ["Tolerancia (%)", "±3", None, None],
                ["Peso (Kg)", "10.5", "12.5", "16.5"],
                ["Dimensiones (mm)", "1020x670x30", "1480x670x35", "1250x992x40"],
                ["Máxima tensión del sistema (V)", "1000V", None, None],
                ["Fusible (A)", "15", None, None],
            ],
        }],
        "requires_ocr": False,
    }]
    candidates = PVParameterExtractor().extract(
        pages, source_file="red-solar-csun-series.pdf", target_model="CSUN165-36M"
    )
    values = {item.canonical_name: item for item in candidates}

    assert values["pv.maximum_power"].value == 165.0
    assert values["pv.maximum_power_current"].value == 8.71
    assert values["pv.maximum_power_voltage"].value == 18.95
    assert values["pv.short_circuit_current"].value == 9.15
    assert values["pv.open_circuit_voltage"].value == 22.35
    assert values["pv.weight"].value == 12.5
    assert values["pv.dimensions"].value == "1480x670x35"
    assert values["pv.maximum_system_voltage"].value == 1000.0
    assert values["pv.power_tolerance"].value == 3.0
    assert values["pv.power_tolerance"].unit_basis == "explicit_row_label_unit"

    pmax = values["pv.maximum_power"]
    assert pmax.component_model == "CSUN165-36M"
    assert pmax.provenance.page_number == 1
    assert pmax.provenance.row_label == "Potencia máxima (Pmax)"
    assert pmax.provenance.column_header == "CSUN165-36M"
    assert pmax.verification_status == "UNVERIFIED_CANDIDATE"


def test_never_uses_first_column_when_target_model_is_not_found():
    pages = [{
        "page_number": 1,
        "unit_label": "Page 1",
        "text": "",
        "tables": [{
            "table_number": 1,
            "table_name": "Model specifications",
            "rows": [
                ["Model", "Model-A100", "Model-B165"],
                ["Pmax", "100", "165"],
            ],
        }],
        "requires_ocr": False,
    }]
    candidates = PVParameterExtractor().extract(
        pages, source_file="multi.pdf", target_model="Unknown-Model"
    )
    assert candidates == []


def test_model_discovery_recognizes_spaced_datasheet_headers():
    pages = [{
        "page_number": 1,
        "text": "CSUN 100-36M / CSUN 165-36M / CSUN 200-60M",
        "tables": [],
        "requires_ocr": False,
    }]
    models = PVParameterExtractor().find_models(pages)
    assert models == ["CSUN100-36M", "CSUN165-36M", "CSUN200-60M"]
