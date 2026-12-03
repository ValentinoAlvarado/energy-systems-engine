from __future__ import annotations

import re
import unicodedata
from typing import Any

from energy_engine.catalog.registry import get_component_attributes


_UNIT_PATTERN = (
    r"kWp|Wp|kW|MW|W|kV|mV|V|mA|A|kWh|Wh|Ah|mAh|"
    r"m3/h|m³/h|m3/s|m³/s|m/s|km/h|kg|g|mm2|mm²|cm2|cm²|m2|m²|"
    r"mm|cm|m|°C|ºC|C|%|Hz|kHz|Ω/km|ohm/km|bar|Pa"
)
_VALUE_RE = re.compile(r"[-+]?\d+(?:[.,]\d+)?(?:[eE][-+]?\d+)?")
_UNIT_RE = re.compile(
    rf"(?<![A-Za-z0-9])(?P<unit>{_UNIT_PATTERN})(?![A-Za-z0-9/])",
    re.IGNORECASE,
)
_CONDITION_RE = re.compile(r"\b(STC|NOCT|NMOT|CONTINUOUS|PEAK|SURGE)\b", re.I)


def _normalize(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    without_marks = "".join(
        char for char in normalized if not unicodedata.combining(char)
    )
    return re.sub(r"[^a-z0-9]+", " ", without_marks.lower()).strip()


def _attribute_aliases(attribute: dict[str, Any]) -> list[str]:
    aliases = [
        attribute.get("label", ""),
        attribute.get("id", "").replace("_", " "),
        *attribute.get("aliases", []),
    ]
    return sorted(
        {_normalize(str(value)) for value in aliases if value},
        key=len,
        reverse=True,
    )


def _match_attribute(
    row_label: str,
    attributes: list[dict[str, Any]],
) -> dict[str, Any] | None:
    normalized_label = _normalize(row_label)
    matches: list[tuple[int, dict[str, Any]]] = []
    for attribute in attributes:
        for alias in _attribute_aliases(attribute):
            if len(alias) >= 4 and alias in normalized_label:
                matches.append((len(alias), attribute))
                break
    if not matches:
        return None
    matches.sort(key=lambda item: item[0], reverse=True)
    if len(matches) > 1 and matches[0][0] == matches[1][0]:
        return None
    return matches[0][1]


def _extract_unit(text: str) -> str | None:
    match = _UNIT_RE.search(text or "")
    return match.group("unit") if match else None


def _conversion_factor(source_unit: str, target_unit: str) -> float | None:
    source = source_unit.replace(" ", "").replace("º", "°")
    target = target_unit.replace(" ", "").replace("º", "°")
    if source.lower() == target.lower():
        return 1.0

    conversions = {
        ("kW", "W"): 1000.0,
        ("kWp", "W"): 1000.0,
        ("Wp", "W"): 1.0,
        ("MW", "W"): 1_000_000.0,
        ("kV", "V"): 1000.0,
        ("mV", "V"): 0.001,
        ("mA", "A"): 0.001,
        ("kWh", "kWh"): 1.0,
        ("Wh", "kWh"): 0.001,
        ("mAh", "Ah"): 0.001,
        ("mm", "m"): 0.001,
        ("cm", "m"): 0.01,
        ("km/h", "m/s"): 1 / 3.6,
        ("m³/h", "m³/s"): 1 / 3600,
        ("m3/h", "m³/s"): 1 / 3600,
        ("cm²", "m²"): 0.0001,
        ("mm²", "m²"): 0.000001,
        ("bar", "Pa"): 100000.0,
        ("kHz", "Hz"): 1000.0,
        ("ohm/km", "Ω/km"): 1.0,
    }
    for (candidate_source, candidate_target), factor in conversions.items():
        if source.lower() == candidate_source.lower() and target.lower() == candidate_target.lower():
            return factor
    return None


def _parse_attribute_value(
    cell_text: str,
    row_label: str,
    attribute: dict[str, Any],
) -> tuple[Any, str | None, str] | None:
    value_type = attribute.get("value_type")
    target_unit = attribute.get("unit")

    if value_type not in {"number", "integer"}:
        cleaned = cell_text.strip()
        if not cleaned:
            return None
        return cleaned, target_unit, "text_cell"

    value_matches = list(_VALUE_RE.finditer(cell_text))
    if len(value_matches) != 1:
        return None

    numeric_text = value_matches[0].group(0).replace(",", ".")
    try:
        numeric_value = float(numeric_text)
    except ValueError:
        return None

    source_unit = _extract_unit(cell_text) or _extract_unit(row_label)
    unit_basis = "explicit_cell_or_label_unit"

    if not source_unit:
        source_unit = target_unit
        unit_basis = "canonical_attribute_unit_assigned"

    if source_unit and target_unit:
        factor = _conversion_factor(source_unit, target_unit)
        if factor is None:
            return None
        numeric_value *= factor
    elif source_unit != target_unit:
        return None

    if value_type == "integer":
        if not numeric_value.is_integer():
            return None
        return int(numeric_value), target_unit, unit_basis
    return numeric_value, target_unit, unit_basis


class GenericAttributeExtractor:
    """Extract table attributes by matching labels to the universal catalog.

    It is deliberately conservative: if a row has multiple candidate model
    columns and the requested MPN cannot be identified, the row is not assigned.
    """

    parser_version = "catalog-label-table-extractor-0.1.0"

    def extract(
        self,
        pages: list[dict[str, Any]],
        component_type_id: str,
        source_file: str,
        target_model: str | None = None,
    ) -> list[dict[str, Any]]:
        attributes = get_component_attributes(component_type_id)
        candidates: list[dict[str, Any]] = []

        for page in pages:
            page_text = str(page.get("text") or "")
            conditions = {
                match.group(1).upper()
                for match in _CONDITION_RE.finditer(page_text)
            }
            reference_condition = (
                next(iter(conditions)) if len(conditions) == 1 else None
            )

            for table in page.get("tables", []):
                rows = table.get("rows", [])
                if not rows:
                    continue

                selected_column: int | None = None
                selected_header: str | None = None
                if target_model:
                    target_key = _normalize(target_model)
                    for header_row in rows:
                        for column_index, cell in enumerate(header_row):
                            if target_key and target_key in _normalize(str(cell or "")):
                                selected_column = column_index
                                selected_header = str(cell)
                                break
                        if selected_column is not None:
                            break

                for row_index, row in enumerate(rows):
                    if not row or len(row) < 2:
                        continue
                    label = str(row[0] or "").strip()
                    attribute = _match_attribute(label, attributes)
                    if attribute is None:
                        continue

                    populated = [
                        (index, str(cell).strip())
                        for index, cell in enumerate(row[1:], start=1)
                        if cell is not None and str(cell).strip()
                    ]
                    if not populated:
                        continue

                    value_index: int | None = None
                    cell_text: str | None = None
                    if selected_column is not None:
                        if selected_column < len(row) and row[selected_column] not in (None, ""):
                            value_index = selected_column
                            cell_text = str(row[selected_column]).strip()
                        elif len(populated) == 1:
                            value_index, cell_text = populated[0]
                    elif len(populated) == 1:
                        value_index, cell_text = populated[0]
                    else:
                        # More than one populated model column: do not guess.
                        continue

                    if value_index is None or cell_text is None:
                        continue

                    parsed = _parse_attribute_value(cell_text, label, attribute)
                    if parsed is None:
                        continue
                    value, unit, unit_basis = parsed

                    column_header = selected_header
                    if column_header is None:
                        previous_row = rows[row_index - 1] if row_index > 0 else []
                        if value_index < len(previous_row):
                            column_header = str(previous_row[value_index] or "") or None

                    evidence_text = " | ".join(
                        str(cell).strip()
                        for cell in row
                        if cell is not None and str(cell).strip()
                    )
                    candidates.append(
                        {
                            "attribute_id": attribute["id"],
                            "label": attribute["label"],
                            "value": value,
                            "unit": unit,
                            "original_value": cell_text,
                            "unit_basis": unit_basis,
                            "reference_condition": reference_condition,
                            "verification_status": "UNVERIFIED_CANDIDATE",
                            "evidence_text": evidence_text,
                            "provenance": {
                                "source_file": source_file,
                                "page_number": page.get("page_number"),
                                "table_name": table.get("table_name"),
                                "table_number": table.get("table_number"),
                                "row_index": row_index + 1,
                                "column_index": value_index + 1,
                                "column_header": column_header,
                                "row_label": label,
                                "extraction_method": "catalog_label_pdf_table",
                                "parser_version": self.parser_version,
                            },
                        }
                    )

        return candidates
