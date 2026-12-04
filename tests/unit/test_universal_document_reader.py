from energy_engine.datasheet_parser.universal_reader import read_universal_document


def test_text_document_extracts_unverified_generic_parameter_candidates():
    result = read_universal_document(
        "datasheet.txt",
        b"Rated power: 5 kW\nNominal voltage = 48 V\n",
    )
    candidates = result["attribute_candidates"]
    assert result["file_format"] == "TXT"
    assert result["candidate_count"] == 2
    power = next(item for item in candidates if item["label_original"] == "Rated power")
    assert power["value"] == 5
    assert power["unit_original"] == "kW"
    assert power["value_si"] == 5000
    assert power["unit_si"] == "W"
    assert power["verification_status"] == "UNVERIFIED_CANDIDATE"


def test_csv_table_candidate_preserves_row_and_header_evidence():
    result = read_universal_document(
        "datasheet.csv",
        b"Parameter,Value\nRated voltage,48 V\n",
    )
    assert result["candidate_count"] == 1
    candidate = result["attribute_candidates"][0]
    assert candidate["label_original"] == "Rated voltage"
    assert candidate["location"] == "CSV"
    assert candidate["row_index"] == 2
    assert candidate["header"] if "header" in candidate else candidate["model_header"] == "Value"
