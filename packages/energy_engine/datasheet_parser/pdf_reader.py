from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pymupdf


class PDFReader:
    """Extract text, table rows, and geometrically addressable table cells."""

    @staticmethod
    def _cell_record(page: Any, bbox: Any, fallback: Any = None) -> dict[str, Any] | None:
        if bbox is None:
            return None
        rect = pymupdf.Rect(bbox)
        text = page.get_text("text", clip=rect).strip()
        if not text and fallback is not None:
            text = str(fallback).strip()
        return {
            "text": text,
            "bbox": [float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1)],
        }

    def read(self, path: str | Path) -> list[dict[str, Any]]:
        pages: list[dict[str, Any]] = []

        with pymupdf.open(path) as document:
            for page_number, page in enumerate(document, start=1):
                text = page.get_text("text").strip()
                tables: list[dict[str, Any]] = []
                table_error: str | None = None

                try:
                    finder = page.find_tables()
                    for table_number, table in enumerate(finder.tables, start=1):
                        extracted_rows = table.extract() or []
                        header = getattr(table, "header", None)
                        header_names = list(getattr(header, "names", None) or [])
                        header_external = bool(getattr(header, "external", False))

                        # PyMuPDF's plain table extraction can merge text from
                        # visually separate cells in complex multi-model datasheets.
                        # Keep each cell rectangle and extract its text independently.
                        cell_grid: list[list[dict[str, Any] | None]] = []
                        if header_external and header_names:
                            header_boxes = list(getattr(header, "cells", None) or [])
                            header_cells = [
                                self._cell_record(
                                    page,
                                    header_boxes[index] if index < len(header_boxes) else None,
                                    name,
                                )
                                for index, name in enumerate(header_names)
                            ]
                            cell_grid.append(header_cells)

                        for row_index, table_row in enumerate(
                            getattr(table, "rows", []) or []
                        ):
                            boxes = list(getattr(table_row, "cells", None) or [])
                            fallback_index = row_index - 1 if header_external else row_index
                            fallback_row = (
                                extracted_rows[fallback_index]
                                if 0 <= fallback_index < len(extracted_rows)
                                else []
                            )
                            cell_count = max(len(boxes), len(fallback_row))
                            cell_records: list[dict[str, Any] | None] = []
                            for column_index in range(cell_count):
                                bbox = boxes[column_index] if column_index < len(boxes) else None
                                fallback = (
                                    fallback_row[column_index]
                                    if column_index < len(fallback_row)
                                    else None
                                )
                                cell_records.append(
                                    self._cell_record(page, bbox, fallback)
                                )
                            cell_grid.append(cell_records)

                        rows = [list(row) for row in extracted_rows]
                        if header_external and header_names:
                            rows = [header_names] + rows

                        # Rebuild the diagnostic row matrix from isolated cells.
                        # If geometry is incomplete, retain PyMuPDF's own extraction.
                        if cell_grid and any(
                            cell is not None and cell.get("text")
                            for row in cell_grid
                            for cell in row
                        ):
                            geometric_rows = [
                                [
                                    cell.get("text", "") if cell is not None else ""
                                    for cell in row
                                ]
                                for row in cell_grid
                            ]
                            if len(geometric_rows) == len(rows):
                                rows = geometric_rows

                        if rows:
                            tables.append(
                                {
                                    "table_number": table_number,
                                    "table_name": f"Page {page_number} table {table_number}",
                                    "rows": rows,
                                    "cell_grid": cell_grid,
                                    "column_count": max((len(row) for row in rows), default=0),
                                    "header_external": header_external,
                                    "bbox": list(getattr(table, "bbox", ()) or ()),
                                }
                            )
                except (AttributeError, RuntimeError, ValueError) as exc:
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
