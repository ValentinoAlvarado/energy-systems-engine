from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Pattern

from pydantic import BaseModel, ConfigDict

from energy_engine.domain.models.provenance import Provenance


class ExtractedAttributeCandidate(BaseModel):
    """A parser candidate, not an engineering-verified component attribute."""

    model_config = ConfigDict(extra="forbid")

    canonical_name: str
    value: float
    unit: str
    original_value: str
    reference_condition: str | None = None
    evidence_text: str
    verification_status: str = "UNVERIFIED_CANDIDATE"
    provenance: Provenance


@dataclass(frozen=True)
class _ParameterSpec:
    canonical_name: str
    label_pattern: Pattern[str]
    dimension: str


_NUMBER_RE = re.compile(r"[+-]?\d+(?:[.,]\d+)?")
_UNIT_PATTERN = (
    r"(?:kW|mW|W|mV|V|mA|A|"
    r"%\s*/\s*(?:°|º|deg)?\s*C|%\\s*/\\s*K|1\\s*/\\s*K)"
)
_UNIT_AFTER_RE = re.compile(
    rf"^\s*(?P<unit>{_UNIT_PATTERN})(?![A-Za-z0-9/])",
    re.IGNORECASE,
)
_UNIT_BEFORE_RE = re.compile(
    rf"(?P<unit>{_UNIT_PATTERN})(?![A-Za-z0-9/])"
    r"\s*(?:[\]\)]\s*)?(?:[:=]\s*)?$",
    re.IGNORECASE,
)
_CONDITION_RE = re.compile(r"\b(STC|NOCT|NMOT)\b", re.IGNORECASE)


_SPECS = (
    _ParameterSpec(
        "pv.maximum_power",
        re.compile(
            r"(?<![A-Za-z0-9])(?:maximum\s+power|rated\s+power|nominal\s+power|"
            r"p\s*[_\- ]?\s*max|pmax|p\s*[_\- ]?\s*mpp)(?![A-Za-z0-9])",
            re.IGNORECASE,
        ),
        "power",
    ),
    _ParameterSpec(
        "pv.open_circuit_voltage",
        re.compile(
            r"(?<![A-Za-z0-9])(?:open[\s-]*circuit\s+voltage|"
            r"v\s*[_\- ]?\s*oc|voc)(?![A-Za-z0-9])",
            re.IGNORECASE,
        ),
        "voltage",
    ),
    _ParameterSpec(
        "pv.short_circuit_current",
        re.compile(
            r"(?<![A-Za-z0-9])(?:short[\s-]*circuit\s+current|"
            r"i\s*[_\- ]?\s*sc|isc)(?![A-Za-z0-9])",
            re.IGNORECASE,
        ),
        "current",
    ),
    _ParameterSpec(
        "pv.maximum_power_voltage",
        re.compile(
            r"(?<![A-Za-z0-9])(?:voltage\s+at\s+(?:maximum|max\.?|mpp)\s+power|"
            r"v\s*[_\- ]?\s*mpp?)(?![A-Za-z0-9])",
            re.IGNORECASE,
        ),
        "voltage",
    ),
    _ParameterSpec(
        "pv.maximum_power_current",
        re.compile(
            r"(?<![A-Za-z0-9])(?:current\s+at\s+(?:maximum|max\.?|mpp)\s+power|"
            r"i\s*[_\- ]?\s*mpp?)(?![A-Za-z0-9])",
            re.IGNORECASE,
        ),
        "current",
    ),
    _ParameterSpec(
        "pv.voc_temperature_coefficient",
        re.compile(
            r"(?<![A-Za-z0-9])(?:temperature\s+coeff(?:icient)?\.?\s*"
            r"(?:of\s*)?[\[(]?\s*(?:open[\s-]*circuit\s+voltage|voc)|"
            r"(?:beta|β)\s*[_ ]?\s*voc)(?![A-Za-z0-9])",
            re.IGNORECASE,
        ),
        "coefficient",
    ),
    _ParameterSpec(
        "pv.isc_temperature_coefficient",
        re.compile(
            r"(?<![A-Za-z0-9])(?:temperature\s+coeff(?:icient)?\.?\s*"
            r"(?:of\s*)?[\[(]?\s*(?:short[\s-]*circuit\s+current|isc)|"
            r"(?:alpha|α)\s*[_ ]?\s*isc)(?![A-Za-z0-9])",
            re.IGNORECASE,
        ),
        "coefficient",
    ),
)


class PVParameterExtractor:
    """Extract conservative, same-line PV parameter candidates from PDF text."""

    parser_version = "pv-label-rules-0.1.0"

    def extract(
        self,
        pages: list[dict[str, object]],
        source_file: str,
    ) -> list[ExtractedAttributeCandidate]:
        candidates: list[ExtractedAttributeCandidate] = []

        for page in pages:
            page_number = int(page["page_number"])
            page_text = str(page.get("text") or "")
            for raw_line in page_text.splitlines():
                line = " ".join(raw_line.split())
                if not line:
                    continue
                for spec in _SPECS:
                    parsed = self._parse_line(line, spec)
                    if parsed is None:
                        continue

                    value, unit, original_value = parsed
                    condition_match = _CONDITION_RE.search(line)
                    condition = (
                        condition_match.group(1).upper()
                        if condition_match
                        else None
                    )
                    candidates.append(
                        ExtractedAttributeCandidate(
                            canonical_name=spec.canonical_name,
                            value=value,
                            unit=unit,
                            original_value=original_value,
                            reference_condition=condition,
                            evidence_text=line,
                            verification_status="UNVERIFIED_CANDIDATE",
                            provenance=Provenance(
                                source_file=source_file,
                                page_number=page_number,
                                extraction_method="pv_label_regex",
                                parser_version=self.parser_version,
                            ),
                        )
                    )

        return candidates

    @staticmethod
    def _parse_line(
        line: str,
        spec: _ParameterSpec,
    ) -> tuple[float, str, str] | None:
        label_match = spec.label_pattern.search(line)
        if label_match is None:
            return None

        remaining = line[label_match.end():]
        number_match = _NUMBER_RE.search(remaining)
        if number_match is None:
            return None

        prefix = remaining[:number_match.start()]
        suffix = remaining[number_match.end():]

        unit_match = _UNIT_AFTER_RE.match(suffix)
        if unit_match is not None:
            raw_unit = unit_match.group("unit")
        else:
            unit_match = _UNIT_BEFORE_RE.search(prefix)
            if unit_match is None:
                return None
            raw_unit = unit_match.group("unit")

        normalized = PVParameterExtractor._normalize_value_and_unit(
            number_match.group(0),
            raw_unit,
        )
        if normalized is None:
            return None

        value, unit = normalized
        expected_unit = {
            "power": "W",
            "voltage": "V",
            "current": "A",
            "coefficient": "1/K",
        }[spec.dimension]
        if unit != expected_unit:
            return None

        original_value = f"{number_match.group(0)} {raw_unit}"
        return value, unit, original_value

    @staticmethod
    def _normalize_value_and_unit(
        raw_value: str,
        raw_unit: str,
    ) -> tuple[float, str] | None:
        value = float(raw_value.replace(",", "."))
        unit = re.sub(r"\s+", "", raw_unit).replace("º", "°").lower()

        if unit == "kw":
            return value * 1_000.0, "W"
        if unit == "mw":
            return value / 1_000.0, "W"
        if unit == "w":
            return value, "W"
        if unit == "mv":
            return value / 1_000.0, "V"
        if unit == "v":
            return value, "V"
        if unit == "ma":
            return value / 1_000.0, "A"
        if unit == "a":
            return value, "A"
        if unit in {"%/°c", "%/c", "%/degc", "%/k"}:
            return value / 100.0, "1/K"
        if unit == "1/k":
            return value, "1/K"
        return None
