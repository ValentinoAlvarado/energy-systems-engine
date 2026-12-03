import fitz

from energy_engine.datasheet_parser.pipeline import DatasheetIngestionPipeline


def test_pipeline_reads_generated_pdf_and_extracts_pv_candidates(tmp_path):
    path = tmp_path / "sample-panel.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        "Maximum power (Pmax): 165 W\nOpen-circuit voltage (Voc): 22.8 V",
    )
    document.save(path)
    document.close()

    result = DatasheetIngestionPipeline().ingest_pdf(path)

    assert result["page_count"] == 1
    assert "165 W" in result["pages"][0]["text"]
    assert result["attribute_candidate_count"] == 2

    power = next(
        item
        for item in result["attribute_candidates"]
        if item["canonical_name"] == "pv.maximum_power"
    )
    assert power["value"] == 165.0
    assert power["unit"] == "W"
    assert power["verification_status"] == "UNVERIFIED_CANDIDATE"
    assert power["provenance"]["page_number"] == 1
    assert power["provenance"]["source_file"] == "sample-panel.pdf"



def test_pipeline_explains_when_marketing_text_has_no_pv_attributes(tmp_path):
    path = tmp_path / "marketing-brochure.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        "Alto rendimiento y calidad de fabricación\n"
        "La mejor relación calidad coste\n"
        "Indicado para instalaciones aisladas",
    )
    document.save(path)
    document.close()

    result = DatasheetIngestionPipeline().ingest_pdf(path)

    assert result["attribute_candidate_count"] == 0
    assert result["extraction_status"] == "NO_RECOGNIZED_ATTRIBUTES"
    assert result["extraction_diagnostics"]["text_character_count"] > 0
    assert result["extraction_message"]
    assert result["extraction_diagnostics"]["tables_detected"] == 0


def test_pipeline_preserves_original_filename_for_candidate_provenance(tmp_path):
    path = tmp_path / "hashed-storage-name.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Maximum power (Pmax): 165 W")
    document.save(path)
    document.close()

    result = DatasheetIngestionPipeline().ingest_pdf(
        path,
        source_name="CSUN165-36M.pdf",
    )

    assert result["file_name"] == "CSUN165-36M.pdf"
    candidate = result["attribute_candidates"][0]
    assert candidate["provenance"]["source_file"] == "CSUN165-36M.pdf"
