from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict

from energy_engine.domain.models.provenance import Provenance


class ExtractedAttributeCandidate(BaseModel):
    """An extracted candidate; never an automatically verified engineering fact."""

    model_config = ConfigDict(extra="forbid")

    canonical_name: str
    value: float | str
    unit: str | None = None
    original_value: str
    unit_basis: str
    component_model: str | None = None
    reference_condition: str | None = None
    evidence_text: str
    verification_status: str = "UNVERIFIED_CANDIDATE"
    provenance: Provenance


@dataclass(frozen=True)
class PVAttributeSpec:
    canonical_name: str
    aliases: tuple[str, ...]
    unit: str | None
    value_kind: str = "number"


_SPECS = (
    PVAttributeSpec("pv.maximum_power", ("pmax", "potencia maxima", "potencia pico", "potencia nominal", "maximum power", "rated power", "peak power"), "W"),
    PVAttributeSpec("pv.maximum_power_current", ("imp", "current at maximum power"), "A"),
    PVAttributeSpec("pv.maximum_power_voltage", ("vmp", "voltage at maximum power"), "V"),
    PVAttributeSpec("pv.short_circuit_current", ("isc", "corriente de cortocircuito", "short circuit current"), "A"),
    PVAttributeSpec("pv.open_circuit_voltage", ("voc", "tension de circuito abierto", "open circuit voltage"), "V"),
    PVAttributeSpec("pv.power_tolerance", ("tolerancia", "tolerance"), "%"),
    PVAttributeSpec("pv.maximum_system_voltage", ("maxima tension del sistema", "maximum system voltage"), "V"),
    PVAttributeSpec("pv.maximum_series_fuse", ("fusible", "fuse"), "A"),
    PVAttributeSpec("pv.weight", ("peso", "weight"), "kg"),
    PVAttributeSpec("pv.dimensions", ("dimensiones", "dimensions"), "mm", "text"),
    PVAttributeSpec("pv.cell_technology", ("tecnologia de celula", "cell technology", "tipo de celula"), None, "text"),
    PVAttributeSpec("pv.fire_class", ("resistencia al fuego", "fire resistance"), None, "text"),
    PVAttributeSpec("pv.cell_count", ("numero de celulas", "n de celulas", "n° de celulas", "nº de celulas", "cell count"), "cells"),
    PVAttributeSpec("pv.connector_type", ("tipo de conectores", "connector type"), None, "text"),
    PVAttributeSpec("pv.cell_efficiency", ("eficiencia de celula", "cell efficiency"), "%"),
    PVAttributeSpec("pv.isc_temperature_coefficient", ("coef de temp isc", "temperature coefficient isc", "temperature coefficient of isc", "alpha isc"), "%/°C"),
    PVAttributeSpec("pv.voc_temperature_coefficient", ("coef de temp voc", "temperature coefficient voc", "temperature coefficient of voc", "beta voc"), "%/°C"),
    PVAttributeSpec("pv.pmax_temperature_coefficient", ("coef de temp pmax", "temperature coefficient pmax", "temperature coefficient of pmax", "gamma pmax"), "%/°C"),
    PVAttributeSpec("pv.noct", ("temperatura nominal de funcionamiento de celula", "noct"), "°C"),
)

_MODEL_RE = re.compile(
    r"(?<![A-Z0-9])([A-Z][A-Z0-9]*\s*-?\s*\d+[A-Z0-9]*(?:[-_][A-Z0-9]+)+)(?![A-Z0-9])",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"[+-]?\d+(?:[.,]\d+)?")
_CONDITION_RE = re.compile(r"\b(STC|NOCT|NMOT)\b", re.IGNORECASE)
_UNIT_PATTERN = (
    r"(?:W/m2|kWp|Wp|kW|mW|W|kV|mV|V|mA|A|kg|mm|"
    r"%\s*(?:/\s*)?(?:°|º)?\s*C|°C|C|%)"
)
_UNIT_RE = re.compile(
    rf"(?<![A-Za-z0-9])(?P<unit>{_UNIT_PATTERN})(?![A-Za-z0-9/])",
    re.IGNORECASE,
)
_UNIT_AFTER_VALUE_RE = re.compile(
    rf"^\s*(?P<unit>{_UNIT_PATTERN})(?![A-Za-z0-9/])",
    re.IGNORECASE,
)
_UNIT_BEFORE_VALUE_RE = re.compile(
    rf"(?<![A-Za-z0-9])(?P<unit>{_UNIT_PATTERN})(?![A-Za-z0-9/])"
    r"\s*(?:\]\s*)?(?:[:=]\s*)?$",
    re.IGNORECASE,
)


def _plain(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    unaccented = "".join(char for char in normalized if not unicodedata.combining(char)).lower()
    return re.sub(r"[^a-z0-9]+", " ", unaccented).strip()


def _model_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _clean_cell(value: object) -> str:
    return "" if value is None else str(value).strip()


class PVParameterExtractor:
    """Extract PV attributes from table rows or labelled text with provenance."""

    parser_version = "pv-table-label-rules-0.2.0"

    def find_models(self, pages: list[dict]) -> list[str]:
        found: dict[str, str] = {}
        for page in pages:
            corpus = [str(page.get("text") or "")]
            for table in page.get("tables", []):
                for row in table.get("rows", []):
                    corpus.extend(_clean_cell(cell) for cell in row)
            for text in corpus:
                for match in _MODEL_RE.finditer(text.upper()):
                    model = re.sub(r"\s+", "", match.group(1)).replace("_", "-")
                    found.setdefault(_model_key(model), model)
        return list(found.values())

    def extract(
        self,
        pages: list[dict],
        source_file: str,
        target_model: str | None = None,
    ) -> list[ExtractedAttributeCandidate]:
        candidates: list[ExtractedAttributeCandidate] = []
        available_models = self.find_models(pages)
        chosen_model = target_model
        if not chosen_model and len(available_models) == 1:
            chosen_model = available_models[0]

        for page in pages:
            for table in page.get("tables", []):
                candidates.extend(
                    self._extract_table(
                        table=table,
                        page=page,
                        source_file=source_file,
                        target_model=chosen_model,
                        available_models=available_models,
                    )
                )

        # Text fallback is used only when no structured table candidate was found.
        # Multi-model tables are not parsed as plain lines because column identity
        # would be lost and values could be assigned to the wrong component.
        if not candidates and len(available_models) <= 1:
            for page in pages:
                for raw_line in str(page.get("text") or "").splitlines():
                    candidate = self._extract_text_line(raw_line, page, source_file, chosen_model)
                    if candidate is not None:
                        candidates.append(candidate)

        return candidates

    def _extract_table(
        self,
        table: dict,
        page: dict,
        source_file: str,
        target_model: str | None,
        available_models: list[str],
    ) -> list[ExtractedAttributeCandidate]:
        rows = table.get("rows", [])
        if not rows:
            return []

        header_row_index = None
        model_column_index = None
        resolved_model = target_model

        for row_index, row in enumerate(rows):
            for column_index, cell in enumerate(row):
                cell_text = _clean_cell(cell)
                for model in available_models:
                    if _model_key(model) and _model_key(model) in _model_key(cell_text):
                        if target_model and _model_key(target_model) == _model_key(model):
                            header_row_index = row_index
                            model_column_index = column_index
                            resolved_model = model
                            break
                        if not target_model and len(available_models) == 1:
                            header_row_index = row_index
                            model_column_index = column_index
                            resolved_model = model
                            break
            if model_column_index is not None:
                break

        if model_column_index is None and not target_model and not available_models:
            # A single-product datasheet may use a simple Parameter | Value
            # table without an explicit MPN. Accept it only when each recognized
            # parameter row has one populated value in the same column.
            candidate_columns: set[int] = set()
            has_ambiguous_parameter_row = False
            for row in rows:
                if not row or self._match_spec(_clean_cell(row[0])) is None:
                    continue
                populated = [
                    index
                    for index, value in enumerate(row[1:], start=1)
                    if _clean_cell(value)
                ]
                if len(populated) == 1:
                    candidate_columns.add(populated[0])
                elif len(populated) > 1:
                    has_ambiguous_parameter_row = True

            if (
                candidate_columns
                and len(candidate_columns) == 1
                and not has_ambiguous_parameter_row
            ):
                header_row_index = -1
                model_column_index = next(iter(candidate_columns))
                resolved_model = None

        if model_column_index is None:
            return []

        first_data_row = header_row_index + 1 if header_row_index is not None else 0
        results: list[ExtractedAttributeCandidate] = []
        for row_index, row in enumerate(rows):
            if row_index < first_data_row or not row:
                continue

            label = _clean_cell(row[0])
            spec = self._match_spec(label)
            if spec is None:
                continue

            nonempty_values = [
                (index, _clean_cell(value))
                for index, value in enumerate(row[1:], start=1)
                if _clean_cell(value)
            ]
            if not nonempty_values:
                continue

            selected = ""
            selected_index = model_column_index
            is_shared_cell = False
            if model_column_index < len(row):
                selected = _clean_cell(row[model_column_index])

            # Merged cells such as common tolerance/fuse/system-voltage rows
            # apply to every model and are represented by a single populated cell.
            if not selected and len(nonempty_values) == 1:
                selected_index, selected = nonempty_values[0]
                is_shared_cell = True
            if not selected:
                continue

            value, unit, unit_basis = self._parse_cell(selected, spec, label)
            if value is None:
                continue

            column_header = (
                "Merged cell shared by all model columns"
                if is_shared_cell
                else (
                    _clean_cell(rows[header_row_index][selected_index])
                    if header_row_index is not None
                    and header_row_index >= 0
                    and selected_index < len(rows[header_row_index])
                    else (
                        "Unlabelled single-product value column"
                        if resolved_model is None
                        else resolved_model
                    )
                )
            )
            evidence = " | ".join(_clean_cell(cell) for cell in row if _clean_cell(cell))
            page_conditions = {
                match.group(1).upper()
                for match in _CONDITION_RE.finditer(str(page.get("text") or ""))
            }
            condition = next(iter(page_conditions)) if len(page_conditions) == 1 else None
            candidate = ExtractedAttributeCandidate(
                canonical_name=spec.canonical_name,
                value=value,
                unit=unit,
                original_value=selected,
                unit_basis=unit_basis,
                component_model=resolved_model,
                reference_condition=condition,
                evidence_text=evidence,
                provenance=Provenance(
                    source_file=source_file,
                    page_number=page.get("page_number"),
                    section=page.get("unit_label"),
                    table_name=table.get("table_name"),
                    table_number=table.get("table_number"),
                    row_index=row_index + 1,
                    column_index=selected_index + 1,
                    column_header=column_header or resolved_model,
                    row_label=label,
                    extraction_method="pdf_table" if page.get("page_number") else "structured_table",
                    parser_version=self.parser_version,
                    confidence=0.85,
                ),
            )
            results.append(candidate)

        return results

    def _extract_text_line(
        self,
        line: str,
        page: dict,
        source_file: str,
        target_model: str | None,
    ) -> ExtractedAttributeCandidate | None:
        normalized_line = _plain(line)
        matching_specs = [
            (len(_plain(alias)), spec)
            for spec in _SPECS
            for alias in spec.aliases
            if _plain(alias) and _plain(alias) in normalized_line
        ]
        if not matching_specs:
            return None

        # A specific label such as "voltage at maximum power" must take
        # precedence over the shorter substring "maximum power".
        _, spec = max(matching_specs, key=lambda item: item[0])
        number_match = _NUMBER_RE.search(line)
        if number_match is None:
            return None

        suffix = line[number_match.end():]
        prefix = line[:number_match.start()]
        unit_match = _UNIT_AFTER_VALUE_RE.match(suffix)
        if unit_match is None:
            unit_match = _UNIT_BEFORE_VALUE_RE.search(prefix)
        if unit_match is None:
            # A unit later in the same line, e.g. irradiance W/m2, is not
            # evidence for the parameter value located before it.
            return None

        raw_unit = unit_match.group("unit")
        original_value = f"{number_match.group(0)} {raw_unit}"
        value, unit, unit_basis = self._parse_cell(original_value, spec)
        if value is None:
            return None

        conditions = {
            match.group(1).upper()
            for match in _CONDITION_RE.finditer(line)
        }
        reference_condition = (
            next(iter(conditions)) if len(conditions) == 1 else None
        )

        return ExtractedAttributeCandidate(
            canonical_name=spec.canonical_name,
            value=value,
            unit=unit,
            original_value=original_value,
            unit_basis=unit_basis,
            component_model=target_model,
            reference_condition=reference_condition,
            evidence_text=line.strip(),
            provenance=Provenance(
                source_file=source_file,
                page_number=page.get("page_number"),
                section=page.get("unit_label"),
                extraction_method="labelled_text",
                parser_version=self.parser_version,
                confidence=0.7,
            ),
        )

    @staticmethod
    def _match_spec(label: str) -> PVAttributeSpec | None:
        normalized = _plain(label)
        # Acronyms are tested first to avoid ambiguous Spanish wording in some
        # manufacturer tables (e.g. the label says "Tension" but identifier is Imp).
        for spec in _SPECS:
            for alias in sorted(spec.aliases, key=len, reverse=True):
                if _plain(alias) in normalized:
                    return spec
        return None

    @staticmethod
    def _parse_cell(
        raw_value: str,
        spec: PVAttributeSpec,
        row_label: str = "",
    ) -> tuple[float | str | None, str | None, str]:
        value_text = raw_value.strip()
        label_unit_match = _UNIT_RE.search(row_label)
        if spec.value_kind == "text":
            return (
                value_text,
                label_unit_match.group(1) if label_unit_match else spec.unit,
                "explicit_row_label_unit" if label_unit_match else "datasheet_cell",
            )

        number = _NUMBER_RE.search(value_text)
        if number is None:
            return None, None, "unresolved"

        raw_number = number.group(0)
        numeric_value = float(raw_number.replace(",", "."))
        trailing = value_text[number.end():].strip()
        leading = value_text[:number.start()].strip()
        unit_match = _UNIT_RE.search(trailing) or _UNIT_RE.search(leading)

        if spec.canonical_name == "pv.power_tolerance" and "±" in value_text:
            numeric_value = abs(numeric_value)

        if unit_match:
            raw_unit = re.sub(r"\s+", "", unit_match.group(1)).replace("º", "°")
            unit_norm = raw_unit.lower()
            conversions = {
                "kwp": (1_000.0, "W"),
                "wp": (1.0, "W"),
                "kw": (1_000.0, "W"),
                "mw": (0.001, "W"),
                "w": (1.0, "W"),
                "kv": (1_000.0, "V"),
                "mv": (0.001, "V"),
                "v": (1.0, "V"),
                "ma": (0.001, "A"),
                "a": (1.0, "A"),
            }
            if unit_norm in conversions:
                factor, normalized_unit = conversions[unit_norm]
                return numeric_value * factor, normalized_unit, "explicit_unit"
            if unit_norm in {"%/°c", "%/c"}:
                if spec.unit != "%/°C":
                    return None, None, "unit_dimension_mismatch"
                return numeric_value / 100.0, "1/K", "explicit_unit"
            compatible_units = {
                "W": {"w", "kw", "mw"},
                "V": {"v", "mv", "kv"},
                "A": {"a", "ma"},
                "kg": {"kg"},
                "mm": {"mm"},
                "%": {"%"},
                "°C": {"°c", "c"},
                "cells": {"cells"},
            }
            allowed = compatible_units.get(spec.unit or "", {str(spec.unit).lower()})
            if unit_norm not in allowed:
                return None, None, "unit_dimension_mismatch"
            return numeric_value, spec.unit, "explicit_unit"

        if label_unit_match:
            label_unit = re.sub(r"\s+", "", label_unit_match.group(1)).replace("º", "°")
            label_unit_norm = label_unit.lower()
            if spec.unit == "%/°C" and label_unit_norm in {"%°c", "%/°c"}:
                return numeric_value / 100.0, "1/K", "explicit_row_label_unit"
            label_conversions = {
                "wp": (1.0, "W"),
                "kwp": (1_000.0, "W"),
                "kw": (1_000.0, "W"),
                "mw": (0.001, "W"),
                "w": (1.0, "W"),
                "kv": (1_000.0, "V"),
                "mv": (0.001, "V"),
                "v": (1.0, "V"),
                "ma": (0.001, "A"),
                "a": (1.0, "A"),
            }
            if label_unit_norm in label_conversions:
                factor, normalized_unit = label_conversions[label_unit_norm]
                if normalized_unit != spec.unit:
                    return None, None, "unit_dimension_mismatch"
                return numeric_value * factor, normalized_unit, "explicit_row_label_unit"
            expected = {
                "W": {"w"}, "V": {"v"}, "A": {"a"}, "kg": {"kg"},
                "mm": {"mm"}, "%": {"%"}, "°C": {"°c", "c"},
                "cells": {"cells"},
            }
            if spec.unit == "%" and label_unit_norm == "%":
                return numeric_value, "%", "explicit_row_label_unit"
            if label_unit_norm in expected.get(spec.unit or "", {str(spec.unit).lower()}):
                return numeric_value, spec.unit, "explicit_row_label_unit"

        # The attribute dictionary supplies a canonical engineering unit. Keep
        # that basis visible; it is not represented as an explicit printed unit.
        return numeric_value, spec.unit, "canonical_attribute_definition"
