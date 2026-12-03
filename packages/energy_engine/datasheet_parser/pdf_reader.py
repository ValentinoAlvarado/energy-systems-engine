from pathlib import Path
import fitz

class PDFReader:
    """Read selectable text from PDF pages; scanned pages are flagged for OCR."""
    def read(self, path: str | Path) -> list[dict[str, object]]:
        pages: list[dict[str, object]] = []
        with fitz.open(path) as document:
            for index, page in enumerate(document, start=1):
                text = page.get_text("text").strip()
                pages.append({"page_number": index, "text": text, "requires_ocr": not bool(text)})
        return pages