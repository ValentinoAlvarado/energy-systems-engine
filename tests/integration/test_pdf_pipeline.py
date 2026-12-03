import fitz
from energy_engine.datasheet_parser.pipeline import DatasheetIngestionPipeline

def test_pipeline_reads_generated_pdf(tmp_path):
    path = tmp_path / "sample.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Pmax = 165 W")
    doc.save(path)
    doc.close()
    result = DatasheetIngestionPipeline().ingest_pdf(path)
    assert result["page_count"] == 1
    assert "165 W" in result["pages"][0]["text"]