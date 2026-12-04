from __future__ import annotations

import csv
import hashlib
import io
import re
from pathlib import Path
from typing import Any


SUPPORTED_FORMATS = {".pdf", ".docx", ".xlsx", ".xlsm", ".csv", ".txt", ".md"}
VALUE_UNIT = re.compile(
    r"^\s*(?P<value>[-+]?\d[\d.,]*(?:[eE][-+]?\d+)?)\s*(?P<unit>"
    r"kW|MW|mW|W|kVA|MVA|VA|kV|V|mV|kA|A|mA|Ah|kAh|Wh|kWh|MWh|"
    r"Hz|kHz|MHz|s|ms|min|h|d|°C|degC|K|bar|kPa|MPa|Pa|"
    r"m/s|km/h|m3/s|m³/s|m3/h|m³/h|L/h|kg|g|mm|cm|m|mm2|mm²|cm2|cm²|m2|m²|"
    r"W/m2|W/m²|%|rpm|ohm|Ω|mΩ|F|mF|uF|µF|H|mH|dB|Nm|N|"
    r"kWh/Nm3|kWh/Nm³)?\s*$",
    re.IGNORECASE,
)
LABEL_VALUE = re.compile(
    r"^\s*(?P<label>[\wÀ-ÿ][\wÀ-ÿ /().,%_-]{1,90}?)\s*[:=]\s*"
    r"(?P<raw>[-+]?\d[\d.,]*(?:[eE][-+]?\d+)?\s*[A-Za-z°Ωµ²³/%]*)\s*$"
)

UNIT_TO_SI: dict[str, tuple[str, float]] = {
    "kw": ("W", 1_000.0), "mw": ("W", 1_000_000.0), "w": ("W", 1.0),
    "kva": ("VA", 1_000.0), "mva": ("VA", 1_000_000.0), "va": ("VA", 1.0),
    "kv": ("V", 1_000.0), "mv": ("V", 0.001), "v": ("V", 1.0),
    "ka": ("A", 1_000.0), "ma": ("A", 0.001), "a": ("A", 1.0),
    "kah": ("Ah", 1_000.0), "ah": ("Ah", 1.0),
    "mwh": ("Wh", 1_000_000.0), "kwh": ("Wh", 1_000.0), "wh": ("Wh", 1.0),
    "khz": ("Hz", 1_000.0), "mhz": ("Hz", 1_000_000.0), "hz": ("Hz", 1.0),
    "ms": ("s", 0.001), "min": ("s", 60.0), "h": ("s", 3600.0), "s": ("s", 1.0),
    "km/h": ("m/s", 1 / 3.6), "m/s": ("m/s", 1.0),
    "m3/h": ("m3/s", 1 / 3600.0), "m³/h": ("m3/s", 1 / 3600.0),
    "m3/s": ("m3/s", 1.0), "m³/s": ("m3/s", 1.0),
    "mm": ("m", 0.001), "cm": ("m", 0.01), "m": ("m", 1.0),
    "mm2": ("m2", 1e-6), "mm²": ("m2", 1e-6),
    "cm2": ("m2", 1e-4), "cm²": ("m2", 1e-4), "m2": ("m2", 1.0), "m²": ("m2", 1.0),
    "°c": ("K", 1.0), "degc": ("K", 1.0), "k": ("K", 1.0),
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


def _map_attribute(label: str) -> dict[str, Any] | None:
    try:
        from energy_engine.catalog.registry import get_attribute
        candidates = [
            label.strip(),
            label.strip().casefold(),
            re.sub(r"[^a-z0-9]+", "_", label.casefold()).strip("_"),
        ]
        for candidate in candidates:
            match = get_attribute(candidate)
            if match:
                return match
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
    if unit and unit.casefold() in UNIT_TO_SI:
        si_unit, factor = UNIT_TO_SI[unit.casefold()]
        si_value = value * factor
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
                    key = (item["label_original"].casefold(), str(item["value"]), str(item["unit_original"]))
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
                        key = (item["label_original"].casefold(), str(item["value"]), str(item["unit_original"]))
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
