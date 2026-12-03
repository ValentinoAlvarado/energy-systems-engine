from docx import Document
from openpyxl import Workbook

from energy_engine.datasheet_parser.pipeline import DatasheetIngestionPipeline


def test_pipeline_reads_docx_table(tmp_path):
    path = tmp_path / "panel.docx"
    document = Document()
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Parámetro"
    table.cell(0, 1).text = "Valor"
    table.cell(1, 0).text = "Pmax"
    table.cell(1, 1).text = "165 W"
    document.save(path)

    result = DatasheetIngestionPipeline().ingest_file(path)

    assert result["file_type"] == "DOCX"
    assert result["pages"][0]["tables"][0]["rows"][1] == ["Pmax", "165 W"]


def test_pipeline_reads_xlsx_sheet_rows(tmp_path):
    path = tmp_path / "panel.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "PV"
    sheet.append(["Parameter", "CSUN165-36M"])
    sheet.append(["Pmax", "165 W"])
    workbook.save(path)

    result = DatasheetIngestionPipeline().ingest_file(path)

    assert result["file_type"] == "XLSX"
    assert result["available_models"] == ["CSUN165-36M"]
    assert result["attribute_candidate_count"] == 1
    assert result["attribute_candidates"][0]["value"] == 165.0


def test_pipeline_reads_csv_table(tmp_path):
    path = tmp_path / "component.csv"
    path.write_text("Parameter,Value\nPmax,165 W\n", encoding="utf-8")

    result = DatasheetIngestionPipeline().ingest_file(path)

    assert result["file_type"] == "CSV"
    assert result["content_unit_count"] == 1
    assert result["pages"][0]["tables"][0]["rows"][1] == ["Pmax", "165 W"]


def test_image_upload_is_flagged_for_ocr_not_claimed_as_extracted(tmp_path):
    path = tmp_path / "scan.png"
    path.write_bytes(b"image-placeholder")

    result = DatasheetIngestionPipeline().ingest_file(path)

    assert result["status"] == "OCR_REQUIRED"
    assert result["ocr_required_pages"] == ["Image"]
    assert result["attribute_candidate_count"] == 0
