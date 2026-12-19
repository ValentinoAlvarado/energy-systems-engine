"""ModelManifest is deliberately distinct from ExecutionManifest."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _digest(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class ModelManifest(BaseModel):
    """Identity and scope of a calculation model, not of an individual run."""
    model_config = ConfigDict(extra="forbid")
    schema_version: str = "1.0.0"
    manifest_type: str = "MODEL_MANIFEST"
    model_id: str = Field(min_length=1)
    model_version: str = Field(min_length=1)
    implementation_module: str = Field(min_length=1)
    implementation_sha256: str
    equation_ids: list[str] = Field(min_length=1)
    supported_domain: dict[str, Any]
    limitations: list[str]
    determinism: str = "DETERMINISTIC_FOR_IDENTICAL_FINITE_INPUTS"
    model_manifest_sha256: str

    @field_validator("implementation_sha256", "model_manifest_sha256")
    @classmethod
    def digest_format(cls, value: str) -> str:
        if len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("digest must be lowercase SHA-256 hex")
        return value

    @model_validator(mode="after")
    def verify_digest(self) -> "ModelManifest":
        if not self.verify():
            raise ValueError("model_manifest_sha256 does not match model manifest content")
        return self

    @classmethod
    def build(cls, **kwargs: Any) -> "ModelManifest":
        payload = {
            "schema_version": "1.0.0",
            "manifest_type": "MODEL_MANIFEST",
            "determinism": "DETERMINISTIC_FOR_IDENTICAL_FINITE_INPUTS",
            **kwargs,
        }
        payload["model_manifest_sha256"] = _digest(payload)
        return cls.model_validate(payload)

    def verify(self) -> bool:
        payload = self.model_dump(mode="json")
        supplied = payload.pop("model_manifest_sha256")
        return _digest(payload) == supplied
