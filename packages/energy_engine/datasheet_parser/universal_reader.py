from __future__ import annotations

import csv
import hashlib
import io
import re
import unicodedata
from pathlib import Path
from typing import Any


SUPPORTED_FORMATS = {".pdf", ".docx", ".xlsx", ".xlsm", ".csv", ".txt", ".md"}
VALUE_UNIT = re.compile(
    r"^\s*(?P<value>[-+]?\d[\d.,]*(?:[eE][-+]?\d+)?)\s*(?P<unit>"
    r"MW|kW|mW|W|MVA|kVA|VA|MV|kV|mV|V|MA|kA|mA|A|kAh|mAh|Ah|MWh|kWh|Wh|"
    r"Hz|kHz|MHz|s|ms|min|h|d|°C|degC|K|bar|kPa|MPa|Pa|"
    r"m/s|km/h|m3/s|m³/s|m3/h|m³/h|L/h|kg|g|mm|cm|m|mm2|mm²|cm2|cm²|m2|m²|"
    r"W/m2|W/m²|%|rpm|ohm|Ω|mΩ|F|mF|uF|µF|H|mH|dB|Nm|N|"
    r"kWh/Nm3|kWh/Nm³)?\s*$",
)
LABEL_VALUE = re.compile(
    r"^\s*(?P<label>[\wÀ-ÿ][\wÀ-ÿ /().,%_-]{1,90}?)\s*[:=]\s*"
    r"(?P<raw>[-+]?\d[\d.,]*(?:[eE][-+]?\d+)?\s*[A-Za-z°Ωµ²³/%]*)\s*$"
)

UNIT_TO_SI: dict[str, tuple[str, float, float]] = {
    "MW": ("W", 1_000_000.0, 0.0), "kW": ("W", 1_000.0, 0.0),
    "mW": ("W", 0.001, 0.0), "W": ("W", 1.0, 0.0),
    "MVA": ("VA", 1_000_000.0, 0.0), "kVA": ("VA", 1_000.0, 0.0), "VA": ("VA", 1.0, 0.0),
    "MV": ("V", 1_000_000.0, 0.0), "kV": ("V", 1_000.0, 0.0),
    "mV": ("V", 0.001, 0.0), "V": ("V", 1.0, 0.0),
    "MA": ("A", 1_000_000.0, 0.0), "kA": ("A", 1_000.0, 0.0),
    "mA": ("A", 0.001, 0.0), "A": ("A", 1.0, 0.0),
    "kAh": ("Ah", 1_000.0, 0.0), "mAh": ("Ah", 0.001, 0.0), "Ah": ("Ah", 1.0, 0.0),
    "MWh": ("Wh", 1_000_000.0, 0.0), "kWh": ("Wh", 1_000.0, 0.0), "Wh": ("Wh", 1.0, 0.0),
    "MHz": ("Hz", 1_000_000.0, 0.0), "kHz": ("Hz", 1_000.0, 0.0), "Hz": ("Hz", 1.0, 0.0),
    "ms": ("s", 0.001, 0.0), "min": ("s", 60.0, 0.0),
    "h": ("s", 3600.0, 0.0), "d": ("s", 86400.0, 0.0), "s": ("s", 1.0, 0.0),
    "km/h": ("m/s", 1 / 3.6, 0.0), "m/s": ("m/s", 1.0, 0.0),
    "m3/h": ("m3/s", 1 / 3600.0, 0.0), "m³/h": ("m3/s", 1 / 3600.0, 0.0),
    "L/h": ("m3/s", 0.001 / 3600.0, 0.0), "m3/s": ("m3/s", 1.0, 0.0), "m³/s": ("m3/s", 1.0, 0.0),
    "mm": ("m", 0.001, 0.0), "cm": ("m", 0.01, 0.0), "m": ("m", 1.0, 0.0),
    "mm2": ("m2", 1e-6, 0.0), "mm²": ("m2", 1e-6, 0.0),
    "cm2": ("m2", 1e-4, 0.0), "cm²": ("m2", 1e-4, 0.0),
    "m2": ("m2", 1.0, 0.0), "m²": ("m2", 1.0, 0.0),
    "°C": ("K", 1.0, 273.15), "degC": ("K", 1.0, 273.15), "K": ("K", 1.0, 0.0),
    "bar": ("Pa", 100_000.0, 0.0), "MPa": ("Pa", 1_000_000.0, 0.0),
    "kPa": ("Pa", 1_000.0, 0.0), "Pa": ("Pa", 1.0, 0.0),
    "g": ("kg", 0.001, 0.0), "kg": ("kg", 1.0, 0.0),
    "mΩ": ("ohm", 0.001, 0.0), "Ω": ("ohm", 1.0, 0.0), "ohm": ("ohm", 1.0, 0.0),
    "mF": ("F", 0.001, 0.0), "uF": ("F", 1e-6, 0.0), "µF": ("F", 1e-6, 0.0), "F": ("F", 1.0, 0.0),
    "mH": ("H", 0.001, 0.0), "H": ("H", 1.0, 0.0),
    "%": ("1", 0.01, 0.0),
}


def _number(raw: str) -> float:
    token = raw.strip().replace(" ", "")
    if "," in token and "." in token:
        if token.rfind(",") > token.rfind("."):
            token = token.replace(".", "").replace(",", ".")
        else:
            token = token.replace(",", "")
    else:
        token = token.replace(",", ".")
    return float(token)


def _normalise_attribute_label(value: str) -> str:
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def _map_attribute(label: str) -> dict[str, Any] | None:
    """Map only exact normalized catalogue labels/aliases; never fuzzy-guess."""
    try:
        from energy_engine.catalog.registry import get_attributes

        target = _normalise_attribute_label(label)
        for attribute in get_attributes():
            aliases = [
                attribute.get("id", ""),
                attribute.get("label", ""),
                *attribute.get("aliases", []),
            ]
            if any(_normalise_attribute_label(alias) == target for alias in aliases if alias):
                return attribute
    except (ImportError, KeyError, ValueError):
        return None
    return None


def _candidate(
    label: str,
    raw_value: str,
    location: str,
    evidence: str,
    row: int | None = None,
    column: int | None = None,
    header: str | None = None,
) -> dict[str, Any] | None:
    match = VALUE_UNIT.match(raw_value)
    if not match:
        return None
    value = _number(match.group("value"))
    unit = match.group("unit") or None
    si_unit = None
    si_value = None
    if unit and unit in UNIT_TO_SI:
        si_unit, factor, offset = UNIT_TO_SI[unit]
        si_value = value * factor + offset
    definition = _map_attribute(label)
    return {
        "label_original": label.strip(),
        "attribute_id": definition.get("id") if definition else None,
        "attribute_label": definition.get("label") if definition else None,
        "value": value,
        "unit_original": unit,
        "value_si": si_value,
        "unit_si": si_unit,
        "model_header": header,
        "location": location,
        "row_index": row,
        "column_index": column,
        "evidence_text": evidence.strip(),
        "verification_status": "UNVERIFIED_CANDIDATE",
        "mapping_status": "CANONICAL_CANDIDATE" if definition else "UNMAPPED_CANDIDATE",
    }


def _extract_candidates(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for record in records:
        location = str(record.get("location", "Documento"))
        for line in str(record.get("text", "")).splitlines():
            found = LABEL_VALUE.match(line)
            if found:
                item = _candidate(found.group("label"), found.group("raw"), location, line)
                if item:
                    key = (
                        item["label_original"].casefold(),
                        str(item["value"]),
                        str(item["unit_original"]),
                        str(item.get("location") or ""),
                        str(item.get("row_index") or ""),
                        str(item.get("column_index") or ""),
                        str(item.get("model_header") or ""),
                        str(item.get("evidence_text") or ""),
                    )
                    if key not in seen:
                        candidates.append(item)
                        seen.add(key)
        for table in record.get("tables", []):
            rows = table.get("rows", [])
            if not rows:
                continue
            header = [str(cell or "").strip() for cell in rows[0]]
            for row_index, row in enumerate(rows[1:], start=2):
                cells = [str(cell or "").strip() for cell in row]
                if not cells:
                    continue
                label = cells[0]
                if not label:
                    continue
                for column_index, cell in enumerate(cells[1:], start=2):
                    item = _candidate(
                        label,
                        cell,
                        location,
                        " | ".join(cells),
                        row=row_index,
                        column=column_index,
                        header=header[column_index - 1] if column_index - 1 < len(header) else None,
                    )
                    if item:
                        key = (
                        item["label_original"].casefold(),
                        str(item["value"]),
                        str(item["unit_original"]),
                        str(item.get("location") or ""),
                        str(item.get("row_index") or ""),
                        str(item.get("column_index") or ""),
                        str(item.get("model_header") or ""),
                        str(item.get("evidence_text") or ""),
                    )
                        if key not in seen:
                            candidates.append(item)
                            seen.add(key)
    return candidates


def read_universal_document(filename: str, content: bytes) -> dict[str, Any]:
    """Extract raw text, tables and generic numerical candidates from engineering files.

    Candidate mapping is advisory only. Every value remains unverified and must
    be assigned to the correct component/model/operating condition by a reviewer.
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
        try:
            for index, page in enumerate(document, start=1):
                text = page.get_text("text") or ""
                tables: list[dict[str, Any]] = []
                try:
                    finder = page.find_tables()
                    for table_index, table in enumerate(finder.tables, start=1):
                        rows = table.extract() or []
                        if rows:
                            tables.append({
                                "table": f"Página {index}, tabla {table_index}",
                                "table_number": table_index,
                                "rows": rows,
                                "bbox": list(getattr(table, "bbox", ()) or ()),
                            })
                except (AttributeError, RuntimeError, ValueError) as exc:
                    warnings.append(
                        f"Página {index}: no se pudieron detectar tablas ({type(exc).__name__}: {exc})."
                    )
                records.append({
                    "location": f"Página {index}",
                    "text": text,
                    "tables": tables,
                })
                if len(text.strip()) < 20 and page.get_images():
                    warnings.append(f"Página {index}: posible contenido escaneado; OCR pendiente.")
        finally:
            document.close()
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
        try:
            for sheet in workbook.worksheets:
                rows = []
                for row_index, row in enumerate(sheet.iter_rows(values_only=True), start=1):
                    rows.append([None if value is None else str(value) for value in row])
                    if row_index >= 10_000:
                        warnings.append(
                            f"Hoja {sheet.title}: lectura limitada a las primeras 10 000 filas."
                        )
                        break
                records.append({
                    "location": f"Hoja {sheet.title}",
                    "text": "",
                    "tables": [{"table": sheet.title, "rows": rows}],
                })
        finally:
            workbook.close()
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

    candidates = _extract_candidates(records)
    digest = hashlib.sha256(content).hexdigest()
    return {
        "document_id": digest,
        "file_name": Path(filename).name,
        "file_format": suffix.lstrip(".").upper(),
        "sha256": digest,
        "byte_size": len(content),
        "records": records,
        "searchable_text": "\n".join(text_fragments),
        "attribute_candidates": candidates,
        "candidate_count": len(candidates),
        "warnings": warnings,
        "extraction_status": "CANDIDATES_FOUND" if candidates else ("RAW_EVIDENCE_EXTRACTED" if text_fragments else "NO_TEXT_FOUND"),
        "semantic_mapping": "ADVISORY_ONLY",
        "verification_status": "UNVERIFIED_SOURCE_CONTENT",
    }
