"""Integrity-checked execution manifests for reproducible ESE calculations.

The execution fingerprint identifies the declared inputs and software context.
The manifest digest protects the complete record, including outputs and timestamp.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Mapping, Sequence

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def canonical_json_bytes(payload: Any) -> bytes:
    serialized = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return serialized.encode("utf-8")


def sha256_json(payload: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(payload)).hexdigest()


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


class ArtifactDigest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    artifact_id: str = Field(min_length=1)
    relative_path: str = Field(min_length=1)
    sha256: str
    size_bytes: int = Field(ge=0)
    media_type: str | None = None

    @field_validator("sha256")
    @classmethod
    def validate_sha256(cls, value: str) -> str:
        if not _SHA256_RE.fullmatch(value):
            raise ValueError("sha256 must be a lowercase 64-character hexadecimal digest")
        return value

    @field_validator("relative_path")
    @classmethod
    def validate_relative_path(cls, value: str) -> str:
        if "\\" in value:
            raise ValueError("relative_path must use POSIX separators")
        path = PurePosixPath(value)
        if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
            raise ValueError("relative_path must be normalized and must not traverse directories")
        return path.as_posix()


def _artifact_payload(items: Sequence[ArtifactDigest | Mapping[str, Any]]) -> list[dict[str, Any]]:
    parsed = [
        item.model_dump(mode="json") if isinstance(item, ArtifactDigest)
        else ArtifactDigest.model_validate(item).model_dump(mode="json")
        for item in items
    ]
    return sorted(parsed, key=lambda item: item["artifact_id"])


def _fingerprint_payload(payload: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": payload["schema_version"],
        "engine_version": payload["engine_version"],
        "source_revision": payload["source_revision"],
        "system_id": payload["system_id"],
        "scenario_id": payload["scenario_id"],
        "model_versions": payload["model_versions"],
        "catalog_versions": payload["catalog_versions"],
        "parameters_sha256": payload["parameters_sha256"],
        "input_artifacts": _artifact_payload(payload["input_artifacts"]),
        "environment": payload["environment"],
    }


class ExecutionManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: str = "1.0.0"
    execution_id: str = Field(min_length=1)
    created_at_utc: AwareDatetime
    engine_version: str = Field(min_length=1)
    source_revision: str = Field(min_length=1)
    system_id: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    model_versions: dict[str, str] = Field(default_factory=dict)
    catalog_versions: dict[str, str] = Field(default_factory=dict)
    parameters_sha256: str
    input_artifacts: list[ArtifactDigest] = Field(default_factory=list)
    output_artifacts: list[ArtifactDigest] = Field(default_factory=list)
    environment: dict[str, str] = Field(default_factory=dict)
    execution_fingerprint: str
    manifest_sha256: str

    @field_validator("created_at_utc")
    @classmethod
    def require_utc(cls, value: datetime) -> datetime:
        if value.utcoffset() != timezone.utc.utcoffset(value):
            raise ValueError("created_at_utc must be normalized to UTC")
        return value

    @field_validator("parameters_sha256", "execution_fingerprint", "manifest_sha256")
    @classmethod
    def validate_digest(cls, value: str) -> str:
        if not _SHA256_RE.fullmatch(value):
            raise ValueError("digest fields must be lowercase 64-character SHA-256 values")
        return value

    @model_validator(mode="after")
    def verify_integrity(self) -> "ExecutionManifest":
        input_ids = [item.artifact_id for item in self.input_artifacts]
        output_ids = [item.artifact_id for item in self.output_artifacts]
        if len(input_ids) != len(set(input_ids)):
            raise ValueError("input artifact_id values must be unique")
        if len(output_ids) != len(set(output_ids)):
            raise ValueError("output artifact_id values must be unique")
        payload = self.model_dump(mode="json", exclude={"manifest_sha256"})
        if self.execution_fingerprint != sha256_json(_fingerprint_payload(payload)):
            raise ValueError("execution_fingerprint does not match declared execution inputs")
        if self.manifest_sha256 != sha256_json(payload):
            raise ValueError("manifest_sha256 does not match manifest content")
        return self


def build_execution_manifest(
    *,
    execution_id: str,
    engine_version: str,
    source_revision: str,
    system_id: str,
    scenario_id: str,
    parameters: Mapping[str, Any],
    input_artifacts: Sequence[ArtifactDigest | Mapping[str, Any]] = (),
    output_artifacts: Sequence[ArtifactDigest | Mapping[str, Any]] = (),
    model_versions: Mapping[str, str] | None = None,
    catalog_versions: Mapping[str, str] | None = None,
    environment: Mapping[str, str] | None = None,
    created_at_utc: datetime | None = None,
) -> ExecutionManifest:
    """Build a validated manifest. Never include credentials or secrets in parameters."""
    timestamp = created_at_utc or datetime.now(timezone.utc)
    if timestamp.utcoffset() != timezone.utc.utcoffset(timestamp):
        raise ValueError("created_at_utc must be normalized to UTC")
    payload: dict[str, Any] = {
        "schema_version": "1.0.0",
        "execution_id": execution_id,
        "created_at_utc": timestamp.isoformat().replace("+00:00", "Z"),
        "engine_version": engine_version,
        "source_revision": source_revision,
        "system_id": system_id,
        "scenario_id": scenario_id,
        "model_versions": dict(model_versions or {}),
        "catalog_versions": dict(catalog_versions or {}),
        "parameters_sha256": sha256_json(parameters),
        "input_artifacts": _artifact_payload(input_artifacts),
        "output_artifacts": _artifact_payload(output_artifacts),
        "environment": dict(environment or {}),
    }
    payload["execution_fingerprint"] = sha256_json(_fingerprint_payload(payload))
    payload["manifest_sha256"] = sha256_json(payload)
    return ExecutionManifest.model_validate(payload)
