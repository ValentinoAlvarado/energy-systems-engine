"""Versioned ESE -> NOMOYRA GRID TWIN telemetry contract adapter."""
from __future__ import annotations

import hashlib
import json
from datetime import timezone
from typing import Any, Mapping

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

CONTRACT_ID = "nomoyra-twin-telemetry-envelope"
CONTRACT_VERSION = "2.0.0"


def _canonical_sha256(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class Lineage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_record_id: str = Field(min_length=1)
    parent_observation_ids: list[str] = Field(default_factory=list)
    source_execution_fingerprint: str | None = None
    source_manifest_sha256: str | None = None
    transformation_id: str = "identity-preserving-adapter"
    transformation_version: str = CONTRACT_VERSION


class SystemContext(BaseModel):
    """Explicit A/B/C architecture boundary; never inferred from project or asset names."""
    model_config = ConfigDict(extra="forbid")
    system_id: str = Field(min_length=1)
    system_class: str = Field(pattern=r"^(EXPERIMENTAL_PLANT|UNIVERSAL_EMBEDDED_PLATFORM|INTER_SYSTEM_INTEGRATION)$")
    bom_domain: str = Field(pattern=r"^(BOM-A|BOM-B|BOM-C)$")
    boundary_id: str = Field(min_length=1)


class TwinTelemetryEnvelope(BaseModel):
    """Integration envelope; not proof of a deployed Twin ingestion endpoint."""
    model_config = ConfigDict(extra="forbid")
    contract_id: str = CONTRACT_ID
    contract_version: str = CONTRACT_VERSION
    event_id: str = Field(min_length=1)
    event_timestamp_utc: AwareDatetime
    producer: str = "energy-systems-engine"
    target: str = "NOMOYRA_GRID_TWIN"
    tenant_id: str
    project_id: str
    site_id: str
    system_id: str
    system_context: SystemContext
    experiment_id: str
    run_id: str
    observation_id: str
    asset_id: str
    signal_id: str
    variable_id: str
    value: float | str | bool
    unit: str
    origin: str
    quality: str
    uncertainty_abs: float | None = None
    sample_interval_s: float | None = None
    aggregation_window_s: float | None = None
    instrument_model: str | None = None
    instrument_serial: str | None = None
    calibration_id: str | None = None
    time_sync_status: str
    provenance: dict[str, Any]
    quality_flags: list[str]
    lineage: Lineage
    source_observation: dict[str, Any]
    payload_sha256: str

    @field_validator("event_timestamp_utc")
    @classmethod
    def timestamp_is_utc(cls, value: AwareDatetime) -> AwareDatetime:
        if value.utcoffset() != timezone.utc.utcoffset(value):
            raise ValueError("event_timestamp_utc must be normalized to UTC")
        return value

    @field_validator("payload_sha256")
    @classmethod
    def sha256_format(cls, value: str) -> str:
        if len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("payload_sha256 must be lowercase SHA-256 hex")
        return value


def adapt_ese_observation(
    observation: Mapping[str, Any] | BaseModel,
    *,
    parent_observation_ids: list[str] | None = None,
    source_execution_fingerprint: str | None = None,
    source_manifest_sha256: str | None = None,
    system_context: SystemContext | Mapping[str, Any] | None = None,
) -> TwinTelemetryEnvelope:
    """Preserve ESE identity, UTC timestamp, value, quality, provenance and lineage."""
    source = observation.model_dump(mode="json") if hasattr(observation, "model_dump") else dict(observation)
    required = (
        "tenant_id", "project_id", "site_id", "system_id", "experiment_id",
        "run_id", "observation_id", "timestamp_utc", "asset_id", "signal_id",
        "variable_id", "value", "unit", "origin", "quality",
    )
    missing = [key for key in required if key not in source]
    if missing:
        raise ValueError(f"missing ESE telemetry fields: {missing}")

    if system_context is None:
        raise ValueError("system_context is required; architecture boundary is never inferred")
    system_context = SystemContext.model_validate(system_context)
    if system_context.system_id != str(source["system_id"]):
        raise ValueError("system_context.system_id must match source system_id")

    provenance = dict(source.get("provenance") or {})
    inherited = provenance.get("lineage") or {}
    lineage = Lineage(
        source_record_id=str(inherited.get("source_record_id") or source["observation_id"]),
        parent_observation_ids=(
            list(parent_observation_ids) if parent_observation_ids is not None
            else list(inherited.get("parent_observation_ids", []))
        ),
        source_execution_fingerprint=source_execution_fingerprint or inherited.get("source_execution_fingerprint"),
        source_manifest_sha256=source_manifest_sha256 or inherited.get("source_manifest_sha256"),
        transformation_id="ese-to-nomoyra-twin-identity-preserving",
    )
    timestamp = source["timestamp_utc"]
    if hasattr(timestamp, "isoformat"):
        timestamp = timestamp.isoformat().replace("+00:00", "Z")
    preserved = dict(source)
    preserved["timestamp_utc"] = timestamp
    payload = {
        "contract_id": CONTRACT_ID, "contract_version": CONTRACT_VERSION,
        "event_id": source["observation_id"], "event_timestamp_utc": timestamp,
        "producer": "energy-systems-engine", "target": "NOMOYRA_GRID_TWIN",
        "tenant_id": source["tenant_id"], "project_id": source["project_id"],
        "site_id": source["site_id"], "system_id": source["system_id"],
        "system_context": system_context.model_dump(mode="json"),
        "experiment_id": source["experiment_id"], "run_id": source["run_id"],
        "observation_id": source["observation_id"], "asset_id": source["asset_id"],
        "signal_id": source["signal_id"], "variable_id": source["variable_id"],
        "value": source["value"], "unit": source["unit"], "origin": source["origin"],
        "quality": source["quality"], "uncertainty_abs": source.get("uncertainty_abs"),
        "sample_interval_s": source.get("sample_interval_s"),
        "aggregation_window_s": source.get("aggregation_window_s"),
        "instrument_model": source.get("instrument_model"),
        "instrument_serial": source.get("instrument_serial"),
        "calibration_id": source.get("calibration_id"),
        "time_sync_status": source.get("time_sync_status", "UNKNOWN"),
        "provenance": provenance, "quality_flags": list(source.get("quality_flags") or []),
        "lineage": lineage.model_dump(mode="json"), "source_observation": preserved,
    }
    payload["payload_sha256"] = _canonical_sha256(payload)
    return TwinTelemetryEnvelope.model_validate(payload)


def verify_envelope_digest(envelope: TwinTelemetryEnvelope) -> bool:
    payload = envelope.model_dump(mode="json")
    supplied = payload.pop("payload_sha256")
    return _canonical_sha256(payload) == supplied
