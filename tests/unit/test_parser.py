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
