from pathlib import Path

from .pdf_reader import PDFReader
from .pv_parameters import PVParameterExtractor


class DatasheetIngestionPipeline:
    def __init__(
        self,
        reader: PDFReader | None = None,
        pv_extractor: PVParameterExtractor | None = None,
    ) -> None:
        self.reader = reader or PDFReader()
        self.pv_extractor = pv_extractor or PVParameterExtractor()

    def ingest_pdf(self, path: str | Path) -> dict:
        source_path = Path(path)
        pages = self.reader.read(source_path)
        candidates = self.pv_extractor.extract(
            pages=pages,
            source_file=source_path.name,
        )
        return {
            "file_name": source_path.name,
            "page_count": len(pages),
            "pages": pages,
            "ocr_required_pages": [
                page["page_number"]
                for page in pages
                if page["requires_ocr"]
            ],
            "attribute_candidates": [
                candidate.model_dump(mode="json")
                for candidate in candidates
            ],
            "attribute_candidate_count": len(candidates),
            "status": (
                "TEXT_EXTRACTED"
                if any(page["text"] for page in pages)
                else "OCR_REQUIRED"
            ),
        }
