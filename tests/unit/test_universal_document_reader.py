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

def test_pdf_reader_extracts_table_candidates_from_datasheet(tmp_path):
    import fitz

    document = fitz.open()
    page = document.new_page()

    # Draw a simple ruled table so PyMuPDF can detect its row and column grid.
    for y in (72, 100, 130):
        page.draw_line((50, y), (350, y), color=(0, 0, 0), width=1)
    for x in (50, 200, 350):
        page.draw_line((x, 72), (x, 130), color=(0, 0, 0), width=1)

    page.insert_text((55, 90), "Parameter")
    page.insert_text((205, 90), "Value")
    page.insert_text((55, 120), "Rated voltage")
    page.insert_text((205, 120), "48 V")
    content = document.tobytes()
    document.close()

    result = read_universal_document("datasheet.pdf", content)

    assert result["file_format"] == "PDF"
    assert result["candidate_count"] == 1
    candidate = result["attribute_candidates"][0]
    assert candidate["label_original"] == "Rated voltage"
    assert candidate["value"] == 48
    assert candidate["unit_original"] == "V"
    assert candidate["location"] == "Página 1"
    assert candidate["row_index"] == 2
    assert candidate["verification_status"] == "UNVERIFIED_CANDIDATE"

def test_repeated_identical_table_values_keep_distinct_row_provenance():
    result = read_universal_document(
        "repeated-values.csv",
        b"Parameter,Value\nRated voltage,48 V\nRated voltage,48 V\n",
    )
    candidates = result["attribute_candidates"]
    assert len(candidates) == 2
    assert [item["row_index"] for item in candidates] == [2, 3]

