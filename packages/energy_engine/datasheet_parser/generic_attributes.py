from __future__ import annotations

import re
import unicodedata
from typing import Any

from energy_engine.catalog.registry import (
    get_attribute,
    get_component_attributes,
)


_UNIT_PATTERN = (
    r"%/°C|%/ºC|%/K|%/ºK|V/°C|V/ºC|V/K|A/°C|A/ºC|A/K|W/°C|W/ºC|W/K|"
    r"kWp|Wp|kW|MW|kV|mV|kWh|Wh|Ah|mAh|mA|W|V|A|"
    r"m3/h|m³/h|m3/s|m³/s|m/s|km/h|kg|g|mm2|mm²|cm2|cm²|m2|m²|"
    r"mm|cm|m|°C|ºC|C|%|Hz|kHz|Ω/km|ohm/km|bar|Pa"
)
_VALUE_RE = re.compile(r"[-+]?\d+(?:[.,]\d+)?(?:[eE][-+]?\d+)?")
_UNIT_RE = re.compile(
    rf"(?<![A-Za-z])(?P<unit>{_UNIT_PATTERN})(?![A-Za-z0-9/])",
    re.IGNORECASE,
)
_CONDITION_RE = re.compile(r"\b(STC|NOCT|NMOT|CONTINUOUS|PEAK|SURGE)\b", re.I)
_XTRA_MODEL_RE = re.compile(r"\bXTRA\s*(\d{4}N)\b", re.I)


# Rows whose cells encode more than one canonical attribute.
_SPECIAL_ROWS = {
    "battery voltage range": (
        ("battery_voltage_range_min_v", "battery_voltage_range_max_v"),
        "range",
    ),
    "mppt voltage range": (
        ("mppt_voltage_min_battery_offset_v", "mppt_voltage_max_v"),
        "mppt_offset_range",
    ),
    "max pv open circuit voltage": (
        ("pv_input_voltage_max_v", "pv_input_voltage_max_v_at_25c"),
        "pv_voltage_temperature_pair",
    ),
    "storage temp range": (
        ("storage_temperature_min_c", "storage_temperature_max_c"),
        "range",
    ),
    "storage temperature range": (
        ("storage_temperature_min_c", "storage_temperature_max_c"),
        "range",
    ),
    "rs485 interface": (
        (
            "rs485_interface_specification",
            "rs485_aux_output_voltage_v",
            "rs485_aux_output_current_ma",
        ),
        "rs485_specification",
    ),
}


def _normalize(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    without_marks = "".join(
        char for char in normalized if not unicodedata.combining(char)
    )
    return re.sub(r"[^a-z0-9]+", " ", without_marks.lower()).strip()


def _compact_model(text: str) -> str:
    """Remove punctuation and optional XDS/XDB display suffix from an MPN."""
    compact = re.sub(r"[^A-Z0-9]", "", str(text).upper())
    return re.sub(r"(?:XDS1|XDS2|XDB1)$", "", compact)


def model_matches(target_model: str, column_header: str) -> bool:
    """Match an exact base model even when the MPN includes an XDS/XDB suffix."""
    target = _compact_model(target_model)
    header = re.sub(r"[^A-Z0-9]", "", str(column_header).upper())
    if not target:
        return False
    return re.search(re.escape(target) + r"(?!\d)", header) is not None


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
    """Match a row label by exact phrase/prefix, never by an arbitrary substring."""
    normalized_label = _normalize(row_label)
    matches: list[tuple[int, dict[str, Any]]] = []
    for attribute in attributes:
        best_length = 0
        for alias in _attribute_aliases(attribute):
            if not alias:
                continue
            phrase_match = (
                normalized_label == alias
                or normalized_label.startswith(alias + " ")
            )
            short_code_match = (
                len(alias) == 3
                and re.search(rf"^{re.escape(alias)}(?: |$)", normalized_label)
                is not None
            )
            if phrase_match or short_code_match:
                best_length = max(best_length, len(alias))
        if best_length:
            matches.append((best_length, attribute))

    if not matches:
        return None
    matches.sort(key=lambda item: item[0], reverse=True)
    if len(matches) > 1 and matches[0][0] == matches[1][0]:
        return None
    return matches[0][1]



def _match_attribute_in_text(
    text: str,
    attributes: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Find a specific attribute phrase inside descriptive prose."""
    normalized_text = _normalize(text)
    matches: list[tuple[int, dict[str, Any]]] = []
    for attribute in attributes:
        best_length = 0
        for alias in _attribute_aliases(attribute):
            if not alias:
                continue
            phrase_match = re.search(
                rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])",
                normalized_text,
            )
            if phrase_match:
                best_length = max(best_length, len(alias))
        if best_length:
            matches.append((best_length, attribute))
    if not matches:
        return None
    matches.sort(key=lambda item: item[0], reverse=True)
    if len(matches) > 1 and matches[0][0] == matches[1][0]:
        return None
    return matches[0][1]


def _cell_text(cell: dict[str, Any] | None) -> str:
    return str(cell.get("text") or "").strip() if cell else ""


def _cell_center_x(cell: dict[str, Any] | None) -> float | None:
    if not cell or not cell.get("bbox"):
        return None
    bbox = cell["bbox"]
    return (float(bbox[0]) + float(bbox[2])) / 2.0


def _cell_at_x(
    row: list[dict[str, Any] | None],
    x_position: float,
) -> tuple[int, dict[str, Any]] | None:
    """Return the non-label cell whose rectangle contains the selected model x."""
    matches: list[tuple[float, int, dict[str, Any]]] = []
    for index, cell in enumerate(row):
        if index == 0 or not cell or not cell.get("bbox"):
            continue
        bbox = cell["bbox"]
        x0, x1 = float(bbox[0]), float(bbox[2])
        if x0 - 1.0 <= x_position <= x1 + 1.0:
            matches.append((x1 - x0, index, cell))
    if not matches:
        return None
    # The narrowest containing rectangle is the individual model cell;
    # a wider rectangle is a merged value shared by several model columns.
    matches.sort(key=lambda item: item[0])
    _, index, cell = matches[0]
    return index, cell


def _special_row(
    row_label: str,
    attributes_by_id: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], str] | None:
    normalized = _normalize(row_label)
    for alias, (attribute_ids, mode) in _SPECIAL_ROWS.items():
        if normalized == _normalize(alias):
            definitions = [
                attributes_by_id[item]
                for item in attribute_ids
                if item in attributes_by_id
            ]
            if len(definitions) == len(attribute_ids):
                return definitions, mode
    return None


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
        ("%/°C", "1/K"): 0.01,
        ("%/ºC", "1/K"): 0.01,
        ("%/K", "1/K"): 0.01,
        ("%/ºK", "1/K"): 0.01,
        ("V/°C", "V/K"): 1.0,
        ("V/ºC", "V/K"): 1.0,
        ("A/°C", "A/K"): 1.0,
        ("A/ºC", "A/K"): 1.0,
        ("W/°C", "W/K"): 1.0,
        ("W/ºC", "W/K"): 1.0,
    }
    for (candidate_source, candidate_target), factor in conversions.items():
        if (
            source.lower() == candidate_source.lower()
            and target.lower() == candidate_target.lower()
        ):
            return factor
    return None


def _normalize_numeric_value(
    value: float,
    source_unit: str | None,
    target_unit: str | None,
) -> tuple[float, str | None, str] | None:
    unit_basis = "explicit_cell_or_label_unit"
    if not source_unit:
        source_unit = target_unit
        unit_basis = "canonical_attribute_unit_assigned"

    if source_unit and target_unit:
        factor = _conversion_factor(source_unit, target_unit)
        if factor is None:
            return None
        value *= factor
    elif source_unit != target_unit:
        return None
    return value, target_unit, unit_basis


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

    normalized = _normalize_numeric_value(
        numeric_value,
        _extract_unit(cell_text) or _extract_unit(row_label),
        target_unit,
    )
    if normalized is None:
        return None
    numeric_value, normalized_unit, unit_basis = normalized

    if value_type == "integer":
        if not numeric_value.is_integer():
            return None
        return int(numeric_value), normalized_unit, unit_basis
    return numeric_value, normalized_unit, unit_basis


class GenericAttributeExtractor:
    """Conservative catalog-driven extraction for selectable-text PDF tables."""

    parser_version = "catalog-label-cell-extractor-0.3.0"

    def find_models(self, pages: list[dict[str, Any]]) -> list[str]:
        """Return base model columns such as XTRA2210N found in table headers."""
        found: list[str] = []
        for page in pages:
            for table in page.get("tables", []):
                cell_grid = table.get("cell_grid") or []
                if cell_grid:
                    header_texts = [
                        _cell_text(cell)
                        for row in cell_grid[:3]
                        for cell in row
                    ]
                else:
                    rows = table.get("rows", [])
                    header_texts = [
                        str(cell)
                        for row in rows[:3]
                        for cell in row
                        if cell is not None
                    ]
                for cell_text in header_texts:
                    for match in _XTRA_MODEL_RE.finditer(cell_text):
                        model = f"XTRA{match.group(1).upper()}"
                        if model not in found:
                            found.append(model)
        return found

    def extract(
        self,
        pages: list[dict[str, Any]],
        component_type_id: str,
        source_file: str,
        target_model: str | None = None,
    ) -> list[dict[str, Any]]:
        attributes = get_component_attributes(component_type_id)
        attributes_by_id = {item["id"]: item for item in attributes}
        candidates: list[dict[str, Any]] = []

        for page in pages:
            page_text = str(page.get("text") or "")
            conditions = {
                match.group(1).upper()
                for match in _CONDITION_RE.finditer(page_text)
            }
            page_condition = next(iter(conditions)) if len(conditions) == 1 else None

            for table in page.get("tables", []):
                rows = table.get("rows", [])
                cell_grid = table.get("cell_grid") or []
                if not rows:
                    continue

                selected_column: int | None = None
                selected_header: str | None = None
                selected_model_x: float | None = None
                if target_model:
                    if cell_grid:
                        for header_row in cell_grid[:3]:
                            for column_index, cell in enumerate(header_row):
                                header_text = _cell_text(cell)
                                if header_text and model_matches(target_model, header_text):
                                    selected_column = column_index
                                    selected_header = header_text
                                    selected_model_x = _cell_center_x(cell)
                                    break
                            if selected_column is not None:
                                break
                    else:
                        for header_row in rows[:3]:
                            for column_index, cell in enumerate(header_row):
                                if cell is not None and model_matches(target_model, str(cell)):
                                    selected_column = column_index
                                    selected_header = str(cell)
                                    break
                            if selected_column is not None:
                                break

                for row_index, row in enumerate(rows):
                    geometric_row = (
                        cell_grid[row_index]
                        if row_index < len(cell_grid)
                        else []
                    )
                    if geometric_row:
                        label = _cell_text(geometric_row[0])
                    else:
                        label = str(row[0] or "").strip()
                    if not label:
                        continue
                    special = _special_row(label, attributes_by_id)
                    ordinary_attribute = (
                        None if special else _match_attribute(label, attributes)
                    )
                    if special is None and ordinary_attribute is None:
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
                    if geometric_row and selected_model_x is not None:
                        located = _cell_at_x(geometric_row, selected_model_x)
                        if located is not None:
                            value_index, selected_cell = located
                            cell_text = _cell_text(selected_cell)
                    if cell_text is None and selected_column is not None:
                        if (
                            selected_column < len(geometric_row)
                            and geometric_row
                            and geometric_row[selected_column] is not None
                        ):
                            value_index = selected_column
                            cell_text = _cell_text(geometric_row[selected_column])
                        elif selected_column < len(row) and row[selected_column] not in (None, ""):
                            value_index = selected_column
                            cell_text = str(row[selected_column]).strip()
                        elif len(populated) == 1:
                            value_index, cell_text = populated[0]
                    elif cell_text is None and len(populated) == 1:
                        value_index, cell_text = populated[0]
                    elif cell_text is None and selected_column is None:
                        # Multiple model/value columns without a matched MPN:
                        # do not assign a candidate to an arbitrary variant.
                        continue

                    if value_index is None or cell_text is None:
                        continue

                    definitions: list[dict[str, Any]]
                    mode: str | None = None
                    if special is not None:
                        definitions, mode = special
                    else:
                        definitions = [ordinary_attribute]  # type: ignore[list-item]
                        # Preserve absolute OEM thermal coefficients as absolute data.
                        # Relative catalogue coefficients are normalized only from
                        # percentage-per-temperature units; V/K, A/K and W/K are
                        # stored in dedicated attributes and normalized later using
                        # the corresponding STC reference value.
                        source_unit = _extract_unit(cell_text) or _extract_unit(label)
                        absolute_targets = {
                            ("temperature_coefficient_voc_per_k", "v/k"): "temperature_coefficient_voc_absolute_v_per_k",
                            ("temperature_coefficient_voc_per_k", "v/°c"): "temperature_coefficient_voc_absolute_v_per_k",
                            ("temperature_coefficient_voc_per_k", "v/ºc"): "temperature_coefficient_voc_absolute_v_per_k",
                            ("temperature_coefficient_isc_per_k", "a/k"): "temperature_coefficient_isc_absolute_a_per_k",
                            ("temperature_coefficient_isc_per_k", "a/°c"): "temperature_coefficient_isc_absolute_a_per_k",
                            ("temperature_coefficient_isc_per_k", "a/ºc"): "temperature_coefficient_isc_absolute_a_per_k",
                            ("temperature_coefficient_pmax_per_k", "w/k"): "temperature_coefficient_pmax_absolute_w_per_k",
                            ("temperature_coefficient_pmax_per_k", "w/°c"): "temperature_coefficient_pmax_absolute_w_per_k",
                            ("temperature_coefficient_pmax_per_k", "w/ºc"): "temperature_coefficient_pmax_absolute_w_per_k",
                            ("temperature_coefficient_vmp_per_k", "v/k"): "temperature_coefficient_vmp_absolute_v_per_k",
                            ("temperature_coefficient_vmp_per_k", "v/°c"): "temperature_coefficient_vmp_absolute_v_per_k",
                            ("temperature_coefficient_vmp_per_k", "v/ºc"): "temperature_coefficient_vmp_absolute_v_per_k",
                        }
                        absolute_target = absolute_targets.get(
                            (ordinary_attribute["id"], (source_unit or "").replace(" ", "").casefold())
                        )
                        if absolute_target:
                            absolute_definition = attributes_by_id.get(absolute_target)
                            if absolute_definition is not None:
                                definitions = [absolute_definition]

                    extracted_values: list[tuple[dict[str, Any], Any, str | None, str, str | None]] = []
                    if mode == "rs485_specification":
                        interface_definition, voltage_definition, current_definition = definitions
                        extracted_values.append(
                            (
                                interface_definition,
                                cell_text,
                                interface_definition.get("unit"),
                                "text_cell",
                                None,
                            )
                        )
                        voltage_match = re.search(
                            r"(\d+(?:[.,]\d+)?)\s*V(?:DC)?",
                            cell_text,
                            re.IGNORECASE,
                        )
                        current_match = re.search(
                            r"(\d+(?:[.,]\d+)?)\s*mA",
                            cell_text,
                            re.IGNORECASE,
                        )
                        if voltage_match:
                            extracted_values.append(
                                (
                                    voltage_definition,
                                    float(voltage_match.group(1).replace(",", ".")),
                                    voltage_definition.get("unit"),
                                    "explicit_cell_unit",
                                    "Auxiliary voltage on RS485 connector",
                                )
                            )
                        if current_match:
                            extracted_values.append(
                                (
                                    current_definition,
                                    float(current_match.group(1).replace(",", ".")),
                                    current_definition.get("unit"),
                                    "explicit_cell_unit",
                                    "Maximum auxiliary current on RS485 connector",
                                )
                            )
                    elif mode in {"range", "mppt_offset_range", "pv_voltage_temperature_pair"}:
                        numeric_values = [
                            float(match.group(0).replace(",", "."))
                            for match in _VALUE_RE.finditer(cell_text)
                        ]
                        if len(numeric_values) < 2:
                            continue

                        source_unit = _extract_unit(cell_text) or _extract_unit(label)
                        if mode == "mppt_offset_range":
                            offset_match = re.search(
                                r"\+\s*(\d+(?:[.,]\d+)?)\s*V",
                                cell_text,
                                re.IGNORECASE,
                            )
                            lower_value = (
                                float(offset_match.group(1).replace(",", "."))
                                if offset_match
                                else numeric_values[0]
                            )
                            upper_value = numeric_values[-1]
                            source_unit = "V"
                            values = [lower_value, upper_value]
                            condition_notes = [
                                "Battery voltage + lower offset",
                                "Upper MPPT tracking limit",
                            ]
                        elif mode == "pv_voltage_temperature_pair":
                            values = [numeric_values[0], numeric_values[1]]
                            source_unit = "V"
                            condition_notes = [
                                "At minimum operating environment temperature (OEM footnote ②)",
                                "At 25 °C environment temperature (OEM footnote ③)",
                            ]
                        else:
                            values = [numeric_values[0], numeric_values[-1]]
                            condition_notes = [
                                "Lower bound of OEM range",
                                "Upper bound of OEM range",
                            ]

                        if len(values) != len(definitions):
                            continue
                        for definition, numeric_value, condition_note in zip(
                            definitions,
                            values,
                            condition_notes,
                        ):
                            normalized = _normalize_numeric_value(
                                numeric_value,
                                source_unit,
                                definition.get("unit"),
                            )
                            if normalized is None:
                                continue
                            value, unit, unit_basis = normalized
                            extracted_values.append(
                                (definition, value, unit, unit_basis, condition_note)
                            )
                    else:
                        parsed = _parse_attribute_value(
                            cell_text,
                            label,
                            definitions[0],
                        )
                        if parsed is None:
                            continue
                        value, unit, unit_basis = parsed
                        extracted_values.append(
                            (definitions[0], value, unit, unit_basis, None)
                        )

                    previous_row = rows[row_index - 1] if row_index > 0 else []
                    column_header = selected_header
                    if column_header is None and value_index < len(previous_row):
                        column_header = (
                            str(previous_row[value_index] or "") or None
                        )

                    evidence_text = " | ".join(
                        str(cell).strip()
                        for cell in row
                        if cell is not None and str(cell).strip()
                    )

                    for definition, value, unit, unit_basis, condition_note in extracted_values:
                        candidates.append(
                            {
                                "attribute_id": definition["id"],
                                "label": definition["label"],
                                "value": value,
                                "unit": unit,
                                "original_value": cell_text,
                                "unit_basis": unit_basis,
                                "reference_condition": (
                                    condition_note or page_condition
                                ),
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
                                    "selected_model": target_model,
                                    "extraction_method": "catalog_label_pdf_table",
                                    "parser_version": self.parser_version,
                                },
                            }
                        )

        # Datasheet feature paragraphs often hold efficiency, interface and
        # enclosure facts that are not repeated in the specification tables.
        # Do not let layout-flattened prose overwrite values recovered from
        # geometric table cells on the same page. IP is intentionally retained
        # from both sections because OEM documents can contain conflicting IP codes.
        table_candidate_keys = {
            (item["attribute_id"], item["provenance"].get("page_number"))
            for item in candidates
        }
        for page in pages:
            page_text = str(page.get("text") or "")
            text_conditions = {
                match.group(1).upper()
                for match in _CONDITION_RE.finditer(page_text)
            }
            text_page_condition = (
                next(iter(text_conditions)) if len(text_conditions) == 1 else None
            )
            for line_number, line in enumerate(page_text.splitlines(), start=1):
                for clause in re.split(r"[,;]", line):
                    clause = clause.strip(" •·\t")
                    if not clause:
                        continue
                    attribute = _match_attribute_in_text(clause, attributes)
                    if attribute is None:
                        continue
                    if (
                        attribute["id"] != "ingress_protection_ip"
                        and (attribute["id"], page.get("page_number"))
                        in table_candidate_keys
                    ):
                        continue

                    if attribute["id"] == "ingress_protection_ip":
                        ip_match = re.search(r"\bIP\s*(\d{2})\b", clause, re.I)
                        if not ip_match:
                            continue
                        value: Any = f"IP{ip_match.group(1)}"
                        unit = attribute.get("unit")
                        unit_basis = "explicit_text_code"
                    else:
                        parsed = _parse_attribute_value(clause, line, attribute)
                        if parsed is None:
                            continue
                        value, unit, unit_basis = parsed

                    candidates.append(
                        {
                            "attribute_id": attribute["id"],
                            "label": attribute["label"],
                            "value": value,
                            "unit": unit,
                            "original_value": clause,
                            "unit_basis": unit_basis,
                            "reference_condition": text_page_condition,
                            "verification_status": "UNVERIFIED_CANDIDATE",
                            "evidence_text": line.strip(),
                            "provenance": {
                                "source_file": source_file,
                                "page_number": page.get("page_number"),
                                "section": "PDF selectable text",
                                "line_number": line_number,
                                "extraction_method": "catalog_label_pdf_text",
                                "parser_version": self.parser_version,
                            },
                        }
                    )

        return candidates
