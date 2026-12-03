from pathlib import Path
from .pdf_reader import PDFReader

class DatasheetIngestionPipeline:
    def __init__(self, reader: PDFReader | None = None) -> None:
        self.reader = reader or PDFReader()

    def ingest_pdf(self, path: str | Path) -> dict:
        pages = self.reader.read(path)
        return {
            "file_name": Path(path).name,
            "page_count": len(pages),
            "pages": pages,
            "ocr_required_pages": [p["page_number"] for p in pages if p["requires_ocr"]],
            "status": "TEXT_EXTRACTED" if any(p["text"] for p in pages) else "OCR_REQUIRED",
        }