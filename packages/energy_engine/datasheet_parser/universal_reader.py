from __future__ import annotations

import csv
import hashlib
import io
from pathlib import Path
from typing import Any


SUPPORTED_FORMATS = {".pdf", ".docx", ".xlsx", ".xlsm", ".csv", ".txt", ".md"}


def read_universal_document(filename: str, content: bytes) -> dict[str, Any]:
    """Extract raw text and tabular evidence from common engineering formats.

    This reader does not assign engineering meaning or verify extracted values.
    It deliberately returns source fragments for human mapping to component
    attributes. Scanned PDFs and image files are flagged for a separate OCR stage.
    """
    suffix = Path(filename).suffix.casefold()
    if suffix not in SUPPORTED_FORMATS:
        raise ValueError(f"Formato no soportado: {suffix or 'sin extensión'}")

    records: list[dict[str, Any]] = []
    warnings: list[str] = []

    if suffix == ".pdf":
        try:
            import fitz
        except ImportError as exc:
            raise RuntimeError("Instala PyMuPDF para leer PDF.") from exc
        document = fitz.open(stream=content, filetype="pdf")
        for index, page in enumerate(document, start=1):
            text = page.get_text("text") or ""
            records.append({"location": f"Página {index}", "text": text, "tables": []})
            if len(text.strip()) < 20 and page.get_images():
                warnings.append(f"Página {index}: posible contenido escaneado; OCR pendiente.")
    elif suffix == ".docx":
        from docx import Document
        document = Document(io.BytesIO(content))
        paragraphs = [p.text for p in document.paragraphs if p.text.strip()]
        tables = []
        for table_index, table in enumerate(document.tables, start=1):
            rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
            tables.append({"table": table_index, "rows": rows})
        records.append({"location": "Documento", "text": "\n".join(paragraphs), "tables": tables})
    elif suffix in {".xlsx", ".xlsm"}:
        from openpyxl import load_workbook
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        for sheet in workbook.worksheets:
            rows = [[cell for cell in row] for row in sheet.iter_rows(values_only=True)]
            clean_rows = [[None if value is None else str(value) for value in row] for row in rows]
            records.append({"location": f"Hoja {sheet.title}", "text": "", "tables": [{"table": sheet.title, "rows": clean_rows}]})
    elif suffix == ".csv":
        text = content.decode("utf-8-sig", errors="replace")
        rows = list(csv.reader(io.StringIO(text)))
        records.append({"location": "CSV", "text": text, "tables": [{"table": filename, "rows": rows}]})
    else:
        text = content.decode("utf-8-sig", errors="replace")
        records.append({"location": "Texto", "text": text, "tables": []})

    text_fragments = []
    for record in records:
        if record.get("text"):
            text_fragments.append(record["text"])
        for table in record.get("tables", []):
            for row in table.get("rows", []):
                text_fragments.append(" | ".join("" if cell is None else str(cell) for cell in row))
    return {
        "document_id": hashlib.sha256(content).hexdigest(),
        "file_name": Path(filename).name,
        "file_format": suffix.lstrip(".").upper(),
        "sha256": hashlib.sha256(content).hexdigest(),
        "byte_size": len(content),
        "records": records,
        "searchable_text": "\n".join(text_fragments),
        "warnings": warnings,
        "extraction_status": "RAW_EVIDENCE_EXTRACTED" if text_fragments else "NO_TEXT_FOUND",
        "semantic_mapping": "NOT_PERFORMED",
        "verification_status": "UNVERIFIED_SOURCE_CONTENT",
    }
