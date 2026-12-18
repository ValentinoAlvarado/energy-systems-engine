import hashlib
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from energy_engine.domain.models.execution_manifest import (
    ArtifactDigest,
    ExecutionManifest,
    build_execution_manifest,
    sha256_file,
    sha256_json,
)


def _manifest(**overrides):
    payload = {
        "execution_id": "RUN-001",
        "engine_version": "0.1.0",
        "source_revision": "a" * 40,
        "system_id": "NG-DEMO-165",
        "scenario_id": "CONTROLLED-STC-REFERENCE",
        "parameters": {"series": 1, "parallel": 1, "temperature_c": 25},
        "input_artifacts": [
            {
                "artifact_id": "catalog",
                "relative_path": "data/catalogs/component_registry.json",
                "sha256": "b" * 64,
                "size_bytes": 1024,
                "media_type": "application/json",
            }
        ],
        "model_versions": {"pv_array": "1.2.0"},
        "catalog_versions": {"components": "2026.12"},
        "environment": {"python": "3.13"},
        "created_at_utc": datetime(2026, 12, 18, tzinfo=timezone.utc),
    }
    payload.update(overrides)
    return build_execution_manifest(**payload)


def test_manifest_builds_fingerprints_and_integrity_digest():
    manifest = _manifest()
    assert len(manifest.execution_fingerprint) == 64
    assert len(manifest.manifest_sha256) == 64
    assert manifest.system_id == "NG-DEMO-165"
    assert manifest.model_versions["pv_array"] == "1.2.0"


def test_execution_fingerprint_is_independent_of_timestamp_and_execution_id():
    first = _manifest(execution_id="RUN-001")
    second = _manifest(
        execution_id="RUN-002",
        created_at_utc=datetime(2026, 12, 19, tzinfo=timezone.utc),
    )
    assert first.execution_fingerprint == second.execution_fingerprint
    assert first.manifest_sha256 != second.manifest_sha256


def test_execution_fingerprint_changes_when_an_input_changes():
    first = _manifest()
    second = _manifest(parameters={"series": 2, "parallel": 1, "temperature_c": 25})
    assert first.execution_fingerprint != second.execution_fingerprint


def test_execution_fingerprint_is_stable_for_mapping_key_order():
    first = _manifest(parameters={"series": 1, "parallel": 1})
    second = _manifest(parameters={"parallel": 1, "series": 1})
    assert first.execution_fingerprint == second.execution_fingerprint


def test_manifest_detects_tampered_parameters_digest():
    manifest = _manifest()
    payload = manifest.model_dump(mode="json")
    payload["parameters_sha256"] = "c" * 64
    with pytest.raises(ValidationError, match="execution_fingerprint"):
        ExecutionManifest.model_validate(payload)


def test_manifest_detects_tampered_output_artifact():
    manifest = _manifest(
        output_artifacts=[
            {
                "artifact_id": "report",
                "relative_path": "outputs/report.json",
                "sha256": "d" * 64,
                "size_bytes": 256,
                "media_type": "application/json",
            }
        ]
    )
    payload = manifest.model_dump(mode="json")
    payload["output_artifacts"][0]["sha256"] = "e" * 64
    with pytest.raises(ValidationError, match="manifest_sha256"):
        ExecutionManifest.model_validate(payload)


def test_artifact_rejects_path_traversal_and_invalid_digest():
    with pytest.raises(ValidationError, match="path"):
        ArtifactDigest(
            artifact_id="bad",
            relative_path="../secret.env",
            sha256="a" * 64,
            size_bytes=1,
        )
    with pytest.raises(ValidationError, match="SHA-256"):
        ArtifactDigest(
            artifact_id="bad",
            relative_path="inputs/data.json",
            sha256="not-a-hash",
            size_bytes=1,
        )


def test_duplicate_artifact_ids_are_rejected():
    with pytest.raises(ValidationError, match="unique"):
        _manifest(
            input_artifacts=[
                {"artifact_id": "same", "relative_path": "a.json", "sha256": "a" * 64, "size_bytes": 1},
                {"artifact_id": "same", "relative_path": "b.json", "sha256": "b" * 64, "size_bytes": 2},
            ]
        )


def test_sha256_file_hashes_incrementally(tmp_path):
    path = tmp_path / "payload.bin"
    payload = b"nomoyra-grid" * 100
    path.write_bytes(payload)
    assert sha256_file(path, chunk_size=17) == hashlib.sha256(payload).hexdigest()


def test_sha256_json_rejects_non_finite_numbers():
    with pytest.raises(ValueError):
        sha256_json({"invalid": float("nan")})


def test_manifest_rejects_non_utc_timestamp():
    with pytest.raises(ValueError, match="UTC"):
        _manifest(created_at_utc=datetime.fromisoformat("2026-12-18T12:00:00+05:00"))
