from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pymupdf


class PDFReader:
    """Extract selectable PDF text and detected tables with page provenance."""

    def read(self, path: str | Path) -> list[dict[str, Any]]:
        pages: list[dict[str, Any]] = []

        with pymupdf.open(path) as document:
            for page_number, page in enumerate(document, start=1):
                text = page.get_text("text").strip()
                tables: list[dict[str, Any]] = []

                # PyMuPDF table detection is geometry-based. Keep the original
                # cell matrix so downstream parsers can select model columns.
                try:
                    finder = page.find_tables()
                    for table_number, table in enumerate(finder.tables, start=1):
                        rows = table.extract() or []
                        header = getattr(table, "header", None)
                        header_names = getattr(header, "names", None)
                        has_model_header = any(
                            re.search(r"\d+.*[-_].*[A-Z0-9]+", str(cell), re.IGNORECASE)
                            for row in rows
                            for cell in row
                            if cell is not None
                        )
                        if header_names and not has_model_header:
                            rows = [list(header_names)] + rows
                        if rows:
                            tables.append(
                                {
                                    "table_number": table_number,
                                    "table_name": f"Page {page_number} table {table_number}",
                                    "rows": rows,
                                }
                            )
                except (AttributeError, RuntimeError, ValueError):
                    # Some PDFs have no detectable vector/text tables.
                    tables = []

                pages.append(
                    {
                        "page_number": page_number,
                        "unit_label": f"Page {page_number}",
                        "text": text,
                        "tables": tables,
                        "requires_ocr": not bool(text),
                    }
                )

        return pages
