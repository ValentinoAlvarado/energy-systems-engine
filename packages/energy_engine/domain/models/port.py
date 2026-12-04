from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


VerificationStatus = Literal[
    "UNVERIFIED",
    "USER_DECLARED",
    "VERIFIED_FROM_SOURCE",
    "VERIFIED_EXPERIMENTALLY",
]


class Port(BaseModel):
    """Manufacturer-neutral connection port with traceable evidence.

    Port media, signal vocabularies, protocols, connectors, and custom attributes
    remain open strings/payloads; no vendor-specific enumeration is imposed.
    """
    model_config = ConfigDict(extra="allow")

    port_id: str
    name: str
    medium: str | None = None
    signal_type: str | None = None
    direction: Literal["input", "output", "bidirectional", "unknown"] = "unknown"
    voltage_min_v: float | None = Field(default=None, ge=0)
    voltage_max_v: float | None = Field(default=None, ge=0)
    current_min_a: float | None = Field(default=None, ge=0)
    current_max_a: float | None = Field(default=None, ge=0)
    power_max_w: float | None = Field(default=None, ge=0)
    frequency_min_hz: float | None = Field(default=None, ge=0)
    frequency_max_hz: float | None = Field(default=None, ge=0)
    phase_count: int | None = Field(default=None, ge=1)
    polarity: str | None = None
    physical_layer: str | None = None
    protocol: str | None = None
    baud_rate: int | None = Field(default=None, gt=0)
    terminal_specification: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    verification_status: VerificationStatus = "UNVERIFIED"
    source_reference: str | None = None
    source_revision: str | None = None
    source_location: str | None = None
    evidence_text: str | None = None

    @model_validator(mode="after")
    def validate_ranges(self) -> "Port":
        for lower, upper, label in (
            ("voltage_min_v", "voltage_max_v", "voltage"),
            ("current_min_a", "current_max_a", "current"),
            ("frequency_min_hz", "frequency_max_hz", "frequency"),
        ):
            lo = getattr(self, lower)
            hi = getattr(self, upper)
            if lo is not None and hi is not None and lo > hi:
                raise ValueError(f"{label} minimum cannot exceed maximum")
        return self
