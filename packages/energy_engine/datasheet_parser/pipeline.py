from pathlib import Path

from .pdf_reader import PDFReader
from .pv_parameters import PVParameterExtractor


class DatasheetIngestionPipeline:
    """Ingest PDF datasheets and return traceable PV extraction diagnostics."""

    parser_version = "pdf-pv-ingestion-0.2.0"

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
    ) -> dict:
        source_path = Path(path)
        source_file = source_name or source_path.name
        pages = self.reader.read(source_path)
        available_models = self.pv_extractor.find_models(pages)
        selected_model = available_models[0] if len(available_models) == 1 else None
        candidates = self.pv_extractor.extract(
            pages=pages,
            source_file=source_file,
            target_model=selected_model,
        )

        ocr_required_pages = [
            page["page_number"]
            for page in pages
            if page.get("requires_ocr")
        ]
        table_count = sum(len(page.get("tables", [])) for page in pages)
        table_row_count = sum(
            len(table.get("rows", []))
            for page in pages
            for table in page.get("tables", [])
        )
        image_count = sum(page.get("image_count", 0) for page in pages)
        text_character_count = sum(len(page.get("text", "")) for page in pages)

        if candidates:
            extraction_status = "CANDIDATES_FOUND"
            extraction_message = (
                "Se reconocieron parámetros fotovoltaicos. "
                "Los valores siguen siendo candidatos sin verificar."
            )
        elif ocr_required_pages:
            extraction_status = "OCR_REQUIRED"
            extraction_message = (
                "Hay páginas sin texto seleccionable. Se necesita OCR antes "
                "de evaluar sus tablas o parámetros."
            )
        elif table_count:
            extraction_status = "TABLES_DETECTED_NO_MATCH"
            extraction_message = (
                "Se detectaron tablas, pero las etiquetas o unidades no coinciden "
                "con las reglas PV disponibles. Revise la tabla y amplíe el parser."
            )
        elif image_count:
            extraction_status = "IMAGE_CONTENT_REVIEW"
            extraction_message = (
                "El PDF contiene imágenes y no se reconocieron parámetros PV. "
                "Compruebe si la tabla técnica está incrustada como imagen; "
                "esta versión todavía no ejecuta OCR."
            )
        else:
            extraction_status = "NO_RECOGNIZED_ATTRIBUTES"
            extraction_message = (
                "Se extrajo texto, pero no se reconocieron atributos PV. "
                "Puede ser un folleto sin tabla técnica, una tabla como imagen "
                "o una nomenclatura todavía no cubierta."
            )

        return {
            "file_name": source_file,
            "original_name": source_path.name,
            "stored_name": source_path.name,
            "page_count": len(pages),
            "pages": pages,
            "ocr_required_pages": ocr_required_pages,
            "available_models": available_models,
            "selected_model": selected_model,
            "attribute_candidates": [
                candidate.model_dump(mode="json")
                for candidate in candidates
            ],
            "attribute_candidate_count": len(candidates),
            "status": "TEXT_EXTRACTED" if text_character_count else "OCR_REQUIRED",
            "extraction_status": extraction_status,
            "extraction_message": extraction_message,
            "extraction_diagnostics": {
                "page_count": len(pages),
                "pages_with_text": sum(bool(page.get("text")) for page in pages),
                "text_character_count": text_character_count,
                "tables_detected": table_count,
                "table_rows_detected": table_row_count,
                "images_detected": image_count,
                "ocr_required_pages": ocr_required_pages,
                "candidate_count": len(candidates),
                "parser_version": self.pv_extractor.parser_version,
            },
            "parser_version": self.parser_version,
        }

    def extract_for_model(self, document: dict, target_model: str) -> dict:
        """Re-run extraction for one explicitly selected model column."""
        candidates = self.pv_extractor.extract(
            pages=document["pages"],
            source_file=document.get("file_name", document.get("original_name", "datasheet.pdf")),
            target_model=target_model,
        )
        updated = dict(document)
        updated["selected_model"] = target_model
        updated["attribute_candidates"] = [
            candidate.model_dump(mode="json")
            for candidate in candidates
        ]
        updated["attribute_candidate_count"] = len(candidates)
        diagnostics = dict(updated.get("extraction_diagnostics", {}))
        diagnostics["candidate_count"] = len(candidates)
        updated["extraction_diagnostics"] = diagnostics

        if candidates:
            updated["extraction_status"] = "CANDIDATES_FOUND"
            updated["extraction_message"] = (
                f"Se reconocieron parámetros para {target_model}. "
                "Los valores siguen siendo candidatos sin verificar."
            )
        elif diagnostics.get("tables_detected", 0):
            updated["extraction_status"] = "TABLES_DETECTED_NO_MATCH"
            updated["extraction_message"] = (
                f"No se reconocieron atributos para {target_model}. "
                "Compruebe la columna del modelo y las etiquetas de la tabla."
            )
        elif diagnostics.get("images_detected", 0):
            updated["extraction_status"] = "IMAGE_CONTENT_REVIEW"
            updated["extraction_message"] = (
                f"No se reconocieron atributos PV para {target_model}; "
                "revise si la tabla está incrustada como imagen."
            )
        else:
            updated["extraction_status"] = "NO_RECOGNIZED_ATTRIBUTES"
            updated["extraction_message"] = (
                f"No se reconocieron atributos PV para {target_model}."
            )
        return updated
