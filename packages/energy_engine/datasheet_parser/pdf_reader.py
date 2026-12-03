from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import fitz


class PDFReader:
    """Extract selectable text and recover vector/text tables from each PDF page."""

    def read(self, path: str | Path) -> list[dict[str, Any]]:
        pages: list[dict[str, Any]] = []

        with fitz.open(path) as document:
            for page_number, page in enumerate(document, start=1):
                text = page.get_text("text").strip()
                tables: list[dict[str, Any]] = []
                table_error: str | None = None

                # Table extraction is required for manufacturer datasheets whose
                # technical specifications are laid out in rows and columns.
                try:
                    finder = page.find_tables()
                    for table_number, table in enumerate(finder.tables, start=1):
                        rows = table.extract() or []
                        header = getattr(table, "header", None)
                        header_names = getattr(header, "names", None)
                        has_model_header = any(
                            re.search(
                                r"\d+.*[-_].*[A-Z0-9]+",
                                str(cell),
                                re.IGNORECASE,
                            )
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
                except (AttributeError, RuntimeError, ValueError) as exc:
                    # A PDF may contain no vector table, or only rasterized tables.
                    # Preserve text extraction and report why table detection failed.
                    table_error = f"{type(exc).__name__}: {exc}"

                pages.append(
                    {
                        "page_number": page_number,
                        "unit_label": f"Page {page_number}",
                        "text": text,
                        "tables": tables,
                        "table_detection_error": table_error,
                        "image_count": len(page.get_images(full=True)),
                        "requires_ocr": not bool(text),
                    }
                )

        return pages
