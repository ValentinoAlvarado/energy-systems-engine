import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from energy_engine.domain.models.experiment import TelemetryObservation
from energy_engine.domain.models.model_manifest import ModelManifest
from energy_engine.integrations.nomoyra_twin.adapter import (
    adapt_ese_observation,
    verify_envelope_digest,
)
from energy_engine.reference_cases.ng_demo_165 import run_reference_calculations

ROOT = Path(__file__).parents[2]
FIXTURE_PATH = ROOT / "data" / "reference_cases" / "ng-demo-165" / "ag12-rev-b.fixture.json"


def _fixture():
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def _system_context():
    return {
        "system_id": "NG-DEMO-165",
        "system_class": "EXPERIMENTAL_PLANT",
        "bom_domain": "BOM-A",
        "boundary_id": "NG-DEMO-165-PLANT",
    }


def _system_context():
    return {
        "system_id": "NG-DEMO-165",
        "system_class": "EXPERIMENTAL_PLANT",
        "bom_domain": "BOM-A",
        "boundary_id": "NG-DEMO-165-PLANT",
    }


def _observation():
    return TelemetryObservation.model_validate({
        "tenant_id": "demo-tenant",
        "project_id": "ese-demo",
        "site_id": "lab-peru-01",
        "system_id": "NG-DEMO-165",
        "experiment_id": "EXP-NG165-AC-LOAD-100W-001",
        "run_id": "RUN-PLANNED-001",
        "observation_id": "OBS-00001",
        "timestamp_utc": "2026-12-18T18:00:00Z",
        "asset_id": "MTR-AC-001",
        "signal_id": "SDM120:voltage",
        "variable_id": "ac_voltage_v",
        "value": 220.1,
        "unit": "V",
        "origin": "MEASURED",
        "quality": "SUSPECT",
        "uncertainty_abs": 0.5,
        "sample_interval_s": 1.0,
        "instrument_model": "SDM120-M MID",
        "instrument_serial": "SERIAL-UNVERIFIED",
        "calibration_id": "CAL-HOLD-001",
        "time_sync_status": "HOST_CLOCK_UNVERIFIED",
        "provenance": {
            "source_file": "raw/obs.csv",
            "source_row": 2,
            "lineage": {
                "source_record_id": "RAW-REC-2",
                "parent_observation_ids": ["OBS-ROOT-1"],
                "source_execution_fingerprint": "a" * 64,
            },
        },
        "quality_flags": ["CLOCK_NOT_VERIFIED"],
    })


def test_fixture_has_rev_b_victron_baseline_and_18_selected_assets():
    fixture = _fixture()
    assert fixture["case_id"] == "NG-DEMO-165"
    assert fixture["revision"] == "ESE-Rev.B"
    assert len(fixture["selected_assets"]) == 18
    by_id = {item["asset_id"]: item for item in fixture["selected_assets"]}
    assert by_id["BESS-001"]["mpn"] == "BAT512110740"
    assert by_id["BESS-001"]["manufacturer"] == "Victron Energy"
    assert not any(item["manufacturer"] == "LiTech" for item in fixture["selected_assets"])
    assert fixture["experiment"]["status"] == "PLANNED"


def test_supported_reference_calculations_are_deterministic():
    fixture = _fixture()
    first = run_reference_calculations(fixture)
    second = run_reference_calculations(fixture)
    assert first == second
    assert first["status"] == "CALCULATED_REFERENCE_NOT_EXPERIMENTAL"
    assert first["results"]["battery_nominal_energy_kwh"]["value"] == pytest.approx(1.28)
    assert first["results"]["scheduled_ac_load_energy_wh"]["value"] == pytest.approx(25.0)
    assert first["results"]["pv_mpp_from_tabulated_vmp_imp_w"]["value"] == pytest.approx(165.0545)
    assert "No SimulationRunner call" in first["limitations"][0]


def test_adapter_preserves_identity_timestamp_quality_provenance_and_lineage():
    source = _observation()
    adapted = adapt_ese_observation(source, system_context=_system_context())
    assert adapted.event_id == source.observation_id
    assert adapted.observation_id == source.observation_id
    assert adapted.system_id == source.system_id
    assert adapted.experiment_id == source.experiment_id
    assert adapted.run_id == source.run_id
    assert adapted.event_timestamp_utc == source.timestamp_utc
    assert adapted.quality == source.quality == "SUSPECT"
    assert adapted.origin == source.origin == "MEASURED"
    assert adapted.provenance == source.provenance
    assert adapted.lineage.source_record_id == "RAW-REC-2"
    assert adapted.lineage.parent_observation_ids == ["OBS-ROOT-1"]
    assert adapted.calibration_id == source.calibration_id
    assert adapted.instrument_model == source.instrument_model
    assert adapted.source_observation["observation_id"] == source.observation_id
    assert verify_envelope_digest(adapted)


def test_adapter_never_upgrades_quality_or_origin():
    source = _observation().model_dump(mode="json")
    source["origin"] = "SYNTHETIC"
    source["quality"] = "ESTIMATED"
    adapted = adapt_ese_observation(source, system_context=_system_context())
    assert adapted.origin == "SYNTHETIC"
    assert adapted.quality == "ESTIMATED"


def test_adapter_rejects_non_utc_timestamp():
    source = _observation().model_dump(mode="json")
    source["timestamp_utc"] = "2026-12-18T23:00:00+05:00"
    with pytest.raises(ValidationError):
        adapt_ese_observation(source, system_context=_system_context())


def test_adapter_supports_explicit_lineage_enrichment_without_id_rewrite():
    adapted = adapt_ese_observation(
        _observation(),
        system_context=_system_context(),
        system_context=_system_context(),
        parent_observation_ids=["OBS-PARENT-A", "OBS-PARENT-B"],
        source_manifest_sha256="b" * 64,
    )
    assert adapted.observation_id == "OBS-00001"
    assert adapted.lineage.parent_observation_ids == ["OBS-PARENT-A", "OBS-PARENT-B"]
    assert adapted.lineage.source_manifest_sha256 == "b" * 64


def test_model_manifest_is_distinct_and_integrity_checked():
    manifest = ModelManifest.build(
        model_id="ese.ng165.reference-calculations",
        model_version="1.0.0",
        implementation_module="energy_engine.reference_cases.ng_demo_165",
        implementation_sha256="c" * 64,
        equation_ids=["EQ-PV-MPP-001", "EQ-BAT-001", "EQ-LOAD-ENERGY-001"],
        supported_domain={"case_id": "NG-DEMO-165", "mode": "reference arithmetic"},
        limitations=["Not a dynamic simulation", "Not experimental evidence"],
    )
    assert manifest.manifest_type == "MODEL_MANIFEST"
    assert manifest.verify()
    payload = manifest.model_dump(mode="json")
    payload["model_version"] = "2.0.0"
    with pytest.raises(ValidationError):
        ModelManifest.model_validate(payload)


def test_adapter_requires_explicit_system_context():
    with pytest.raises(ValueError, match="system_context is required"):
        adapt_ese_observation(_observation(), system_context=_system_context())


def test_adapter_rejects_system_context_mismatch():
    mismatch = {
        "system_id": "NOMOYRA-EMBEDDED",
        "system_class": "UNIVERSAL_EMBEDDED_PLATFORM",
        "bom_domain": "BOM-B",
        "boundary_id": "NOMOYRA-EMBEDDED",
    }
    with pytest.raises(ValueError, match="must match source system_id"):
        adapt_ese_observation(_observation(), system_context=mismatch)


def test_fixture_declares_plant_boundary_and_excludes_embedded_bom():
    boundary = _fixture()["system_boundary"]
    assert boundary["system_class"] == "EXPERIMENTAL_PLANT"
    assert boundary["bom_domain"] == "BOM-A"
    assert boundary["integration_peer"]["bom_domain"] == "BOM-B"
    assert "controller PCB" in boundary["excludes"]


def test_adapter_requires_explicit_system_context():
    with pytest.raises(ValueError, match="system_context is required"):
        adapt_ese_observation(_observation())


def test_adapter_rejects_system_context_mismatch():
    mismatch = {
        "system_id": "NOMOYRA-EMBEDDED",
        "system_class": "UNIVERSAL_EMBEDDED_PLATFORM",
        "bom_domain": "BOM-B",
        "boundary_id": "NOMOYRA-EMBEDDED",
    }
    with pytest.raises(ValueError, match="must match source system_id"):
        adapt_ese_observation(_observation(), system_context=mismatch)


def test_fixture_declares_plant_boundary_and_excludes_embedded_bom():
    boundary = _fixture()["system_boundary"]
    assert boundary["system_class"] == "EXPERIMENTAL_PLANT"
    assert boundary["bom_domain"] == "BOM-A"
    assert boundary["integration_peer"]["bom_domain"] == "BOM-B"
    assert "controller PCB" in boundary["excludes"]


def test_twin_envelope_digest_detects_payload_mutation():
    adapted = adapt_ese_observation(_observation(), system_context=_system_context())
    tampered = adapted.model_copy(update={"value": 999.0})
    assert not verify_envelope_digest(tampered)
