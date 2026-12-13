from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


ImplementationStatus = Literal[
    "INTEGRATED",
    "OPTIONAL_MODULE",
    "GATEWAY_REQUIRED",
    "NOT_SUPPORTED",
    "UNKNOWN",
]
ConnectivityVerificationStatus = Literal[
    "UNVERIFIED",
    "USER_DECLARED",
    "VERIFIED_FROM_SOURCE",
    "VERIFIED_EXPERIMENTALLY",
]


class ConnectivityProfile(BaseModel):
    """Connectivity actually provided by one commercial equipment variant.

    This records the manufacturer's interface and exposed capabilities. It is
    not an embedded controller design and does not imply that an external
    gateway, MCU, or protocol converter is present.
    """

    model_config = ConfigDict(extra="allow")

    profile_id: str = Field(min_length=1)
    interface_name: str = Field(min_length=1)
    implementation_status: ImplementationStatus = "UNKNOWN"
    physical_layer: str | None = None
    protocol: str | None = None
    communication_role: Literal[
        "MASTER_CLIENT",
        "SLAVE_SERVER",
        "PEER",
        "PUBLISHER",
        "SUBSCRIBER",
        "UNKNOWN",
    ] = "UNKNOWN"
    capabilities: list[str] = Field(default_factory=list)
    telemetry_points: list[str] = Field(default_factory=list)
    connector: str | None = None
    network_addressing: str | None = None
    baud_rate: int | None = Field(default=None, gt=0)
    data_bits: int | None = Field(default=None, ge=5, le=9)
    parity: str | None = None
    stop_bits: int | None = Field(default=None, ge=1, le=2)
    maximum_nodes: int | None = Field(default=None, gt=0)
    maximum_cable_length_m: float | None = Field(default=None, gt=0)
    register_map_reference: str | None = None
    documentation_reference: str | None = None
    optional_module_part_number: str | None = None
    cloud_dependency: Literal[
        "LOCAL_ONLY",
        "LOCAL_AND_CLOUD",
        "CLOUD_REQUIRED",
        "UNKNOWN",
    ] = "UNKNOWN"
    authentication_security: str | None = None
    verification_status: ConnectivityVerificationStatus = "UNVERIFIED"
    source_reference: str | None = None
    source_revision: str | None = None
    source_location: str | None = None
    evidence_text: str | None = None

    @model_validator(mode="after")
    def validate_evidence(self) -> "ConnectivityProfile":
        self.interface_name = self.interface_name.strip()
        if not self.interface_name:
            raise ValueError("interface_name cannot be blank")
        if self.verification_status == "VERIFIED_FROM_SOURCE":
            if not (
                self.source_reference
                and self.source_revision
                and self.source_location
                and self.evidence_text
            ):
                raise ValueError(
                    "Source verification requires source_reference, source_revision, "
                    "source_location, and evidence_text"
                )
        elif self.verification_status == "VERIFIED_EXPERIMENTALLY":
            if not self.source_reference or not self.evidence_text:
                raise ValueError(
                    "Experimental verification requires a test reference "
                    "and evidence_text"
                )
        if self.implementation_status == "OPTIONAL_MODULE":
            if not self.optional_module_part_number:
                raise ValueError(
                    "OPTIONAL_MODULE requires the manufacturer's module part number"
                )
        return self

    @property
    def is_verified_native(self) -> bool:
        """Only an evidenced native interface with exposed telemetry can pass."""
        evidence_verified = self.verification_status in {
            "VERIFIED_FROM_SOURCE",
            "VERIFIED_EXPERIMENTALLY",
        }
        interface_identified = bool(
            self.protocol and (self.physical_layer or self.connector)
        )
        telemetry_exposed = bool(
            self.telemetry_points or "telemetry_read" in self.capabilities
        )
        return (
            self.implementation_status == "INTEGRATED"
            and evidence_verified
            and interface_identified
            and telemetry_exposed
        )
