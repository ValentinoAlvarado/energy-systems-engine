from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from docx import Document
from openpyxl import load_workbook

from .pdf_reader import PDFReader
from .pv_parameters import PVParameterExtractor


SUPPORTED_EXTENSIONS = {
    ".pdf", ".docx", ".xlsx", ".csv", ".txt",
    ".png", ".jpg", ".jpeg", ".tif", ".tiff",
}


class DatasheetIngestionPipeline:
    """Read common engineering-document formats into one traceable structure."""

    parser_version = "document-ingestion-0.2.0"

    def __init__(
        self,
        reader: PDFReader | None = None,
        pv_extractor: PVParameterExtractor | None = None,
    ) -> None:
        self.reader = reader or PDFReader()
        self.pv_extractor = pv_extractor or PVParameterExtractor()

    def ingest_pdf(
        self,
        path: str | Path,
        source_name: str | None = None,
    ) -> dict[str, Any]:
        """Ingest a PDF while preserving its user-facing source filename."""
        return self.ingest_file(path, source_name=source_name)

    def ingest_file(
        self,
        path: str | Path,
        target_model: str | None = None,
        *,
        source_name: str | None = None,
    ) -> dict[str, Any]:
        source_path = Path(path)
        original_name = Path(source_name).name if source_name else source_path.name
        extension = source_path.suffix.lower()
        if extension not in SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Formato no admitido: {extension or '(sin extensión)'}. "
                f"Formatos admitidos: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
            )

        if extension == ".pdf":
            pages = self.reader.read(source_path)
        elif extension == ".docx":
            pages = self._read_docx(source_path)
        elif extension == ".xlsx":
            pages = self._read_xlsx(source_path)
        elif extension == ".csv":
            pages = self._read_csv(source_path)
        elif extension == ".txt":
            pages = self._read_txt(source_path)
        else:
            pages = [
                {
                    "page_number": None,
                    "unit_label": "Image",
                    "text": "",
                    "tables": [],
                    "requires_ocr": True,
                }
            ]

        available_models = self.pv_extractor.find_models(pages)
        selected_model = target_model
        if not selected_model and len(available_models) == 1:
            selected_model = available_models[0]

        candidates = self.pv_extractor.extract(
            pages=pages,
            source_file=original_name,
            target_model=selected_model,
        )

        physical_pages = [page for page in pages if page["page_number"] is not None]
        ocr_units = [
            page["unit_label"]
            for page in pages
            if page.get("requires_ocr")
        ]
        status = (
            "OCR_REQUIRED"
            if pages and all(page.get("requires_ocr") for page in pages)
            else "TEXT_EXTRACTED"
        )

        candidate_count = len(candidates)
        extraction_status = (
            "ATTRIBUTES_RECOGNIZED"
            if candidate_count
            else ("OCR_REQUIRED" if ocr_units and not any(page.get("text") for page in pages)
                  else "NO_RECOGNIZED_ATTRIBUTES")
        )
        text_character_count = sum(len(str(page.get("text") or "")) for page in pages)
        tables_detected = sum(len(page.get("tables") or []) for page in pages)
        if candidate_count:
            extraction_message = (
                f"Se reconocieron {candidate_count} candidatos de atributos. "
                "Los valores permanecen sin verificar hasta contrastarlos con su fuente."
            )
        elif extraction_status == "OCR_REQUIRED":
            extraction_message = (
                "El documento no contiene texto extraíble y requiere OCR; "
                "no se generaron candidatos."
            )
        else:
            extraction_message = (
                "No se reconocieron atributos fotovoltaicos con las reglas actuales. "
                "El texto y las tablas extraídos se conservan para revisión."
            )

        return {
            "file_name": original_name,
            "file_type": extension.lstrip(".").upper(),
            "page_count": len(physical_pages),
            "content_unit_count": len(pages),
            "pages": pages,
            "ocr_required_pages": ocr_units,
            "available_models": available_models,
            "selected_model": selected_model,
            "attribute_candidates": [
                candidate.model_dump(mode="json") for candidate in candidates
            ],
            "attribute_candidate_count": candidate_count,
            "extraction_status": extraction_status,
            "extraction_message": extraction_message,
            "extraction_diagnostics": {
                "text_character_count": text_character_count,
                "tables_detected": tables_detected,
                "content_units_inspected": len(pages),
                "ocr_required_units": len(ocr_units),
            },
            "status": status,
            "parser_version": self.parser_version,
        }

    def extract_for_model(
        self,
        document: dict[str, Any],
        target_model: str,
    ) -> dict[str, Any]:
        """Re-evaluate an already-read document for a user-selected model."""
        candidates = self.pv_extractor.extract(
            pages=document["pages"],
            source_file=document["file_name"],
            target_model=target_model,
        )
        updated = dict(document)
        updated["selected_model"] = target_model
        updated["attribute_candidates"] = [
            candidate.model_dump(mode="json") for candidate in candidates
        ]
        updated["attribute_candidate_count"] = len(candidates)
        return updated

    @staticmethod
    def _read_docx(path: Path) -> list[dict[str, Any]]:
        document = Document(path)
        paragraphs = [paragraph.text.strip() for paragraph in document.paragraphs]
        tables = []
        for index, table in enumerate(document.tables, start=1):
            rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
            tables.append(
                {
                    "table_number": index,
                    "table_name": f"DOCX table {index}",
                    "rows": rows,
                }
            )
        return [
            {
                "page_number": None,
                "unit_label": "DOCX document",
                "text": "\n".join(text for text in paragraphs if text),
                "tables": tables,
                "requires_ocr": False,
            }
        ]

    @staticmethod
    def _read_xlsx(path: Path) -> list[dict[str, Any]]:
        workbook = load_workbook(path, read_only=True, data_only=True)
        pages = []
        try:
            for worksheet in workbook.worksheets:
                rows = []
                for row in worksheet.iter_rows(values_only=True):
                    values = ["" if value is None else str(value) for value in row]
                    if any(value.strip() for value in values):
                        rows.append(values)
                    if len(rows) >= 10_000:
                        break
                pages.append(
                    {
                        "page_number": None,
                        "unit_label": f"Workbook sheet: {worksheet.title}",
                        "text": "",
                        "tables": [
                            {
                                "table_number": 1,
                                "table_name": worksheet.title,
                                "rows": rows,
                            }
                        ],
                        "requires_ocr": False,
                    }
                )
        finally:
            workbook.close()
        return pages

    @staticmethod
    def _read_csv(path: Path) -> list[dict[str, Any]]:
        try:
            content = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            content = path.read_text(encoding="cp1252")
        rows = list(csv.reader(content.splitlines()))
        return [
            {
                "page_number": None,
                "unit_label": "CSV file",
                "text": content,
                "tables": [
                    {"table_number": 1, "table_name": path.name, "rows": rows}
                ],
                "requires_ocr": False,
            }
        ]

    @staticmethod
    def _read_txt(path: Path) -> list[dict[str, Any]]:
        try:
            content = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            content = path.read_text(encoding="cp1252")
        return [
            {
                "page_number": None,
                "unit_label": "Text file",
                "text": content,
                "tables": [],
                "requires_ocr": False,
            }
        ]
