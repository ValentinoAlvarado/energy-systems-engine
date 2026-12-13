from pathlib import Path

import pytest
from pydantic import ValidationError

from energy_engine.domain.models.experiment import ExperimentRun, TelemetryObservation


def _run(**overrides):
    payload = {
        "tenant_id": "demo-tenant", "project_id": "ese-demo", "site_id": "lab-peru-01",
        "system_id": "NG-DEMO-165", "experiment_id": "EXP-NG165-AC-LOAD-100W-001",
        "run_id": "RUN-PLANNED-001", "scenario_id": "NG165-AC-LOAD-STEP-100W",
        "system_design_revision": "NG-DEMO-165-ELECTRICAL-1",
        "load_schedule": [
            {"stage_id": "BASELINE", "stage_order": 1, "duration_s": 120, "commanded_load_power_w": 0},
            {"stage_id": "LOAD_ON", "stage_order": 2, "duration_s": 900, "commanded_load_power_w": 100, "purpose": "Steady-state load test"},
        ],
    }
    payload.update(overrides)
    return payload


def test_experiment_run_preserves_tenant_site_system_and_ordered_schedule():
    run = ExperimentRun.model_validate(_run())
    assert run.tenant_id == "demo-tenant"
    assert run.system_id == "NG-DEMO-165"
    assert [stage.stage_order for stage in run.load_schedule] == [1, 2]


def test_experiment_run_rejects_duplicate_stage_order():
    payload = _run()
    payload["load_schedule"][1]["stage_order"] = 1
    with pytest.raises(ValidationError, match="unique"):
        ExperimentRun.model_validate(payload)


def test_experiment_run_requires_timezone_aware_timestamps():
    with pytest.raises(ValidationError):
        ExperimentRun.model_validate(_run(started_at_utc="2026-12-13T12:00:00"))


def test_telemetry_observation_preserves_instrument_and_time_lineage():
    observation = TelemetryObservation.model_validate({
        "tenant_id": "demo-tenant", "project_id": "ese-demo", "site_id": "lab-peru-01",
        "system_id": "NG-DEMO-165", "experiment_id": "EXP-NG165-AC-LOAD-100W-001",
        "run_id": "RUN-0001", "observation_id": "OBS-0001",
        "timestamp_utc": "2026-12-13T12:00:00Z", "asset_id": "MTR-AC-001",
        "signal_id": "sdm120-active-power", "variable_id": "ac_active_power_w",
        "value": 100.4, "unit": "W", "origin": "MEASURED", "quality": "UNREVIEWED",
        "instrument_model": "Eastron SDM120-M MID",
        "time_sync_status": "HOST_CLOCK_UNVERIFIED",
        "provenance": {"register_map_revision": "PENDING"},
    })
    assert observation.value == pytest.approx(100.4)
    assert observation.origin == "MEASURED"
    assert observation.time_sync_status == "HOST_CLOCK_UNVERIFIED"


def test_telemetry_rejects_nan_and_synthetic_data_marked_valid():
    payload = {
        "tenant_id": "demo-tenant", "project_id": "ese-demo", "site_id": "lab-peru-01",
        "system_id": "NG-DEMO-165", "experiment_id": "EXP-1", "run_id": "RUN-1",
        "observation_id": "OBS-1", "timestamp_utc": "2026-12-13T12:00:00Z",
        "asset_id": "MTR-AC-001", "signal_id": "active-power",
        "variable_id": "ac_active_power_w", "value": float("nan"), "unit": "W", "origin": "MEASURED",
    }
    with pytest.raises(ValidationError):
        TelemetryObservation.model_validate(payload)
    payload["value"] = 100.0
    payload["origin"] = "SYNTHETIC"
    payload["quality"] = "VALID"
    with pytest.raises(ValidationError, match="synthetic"):
        TelemetryObservation.model_validate(payload)


def test_reference_case_is_planned_and_has_no_fabricated_measurements():
    root = Path(__file__).resolve().parents[2]
    import json
    baseline = json.loads(
        (root / "data" / "reference_cases" / "ng-demo-165" / "device_selection_baseline.json").read_text(encoding="utf-8")
    )
    readiness = baseline["experimental_load_test"]["data_readiness"]
    assert readiness["experiment_status"] == "PLANNED_NOT_EXECUTED"
    assert readiness["measured_dataset_status"] == "NO_MEASUREMENTS_RECORDED"
    assert readiness["ml_training_status"] == "NOT_READY_NO_TRAINING_DATA"



def test_experiment_configuration_file_validates_against_typed_contract():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    path = root / "data" / "reference_cases" / "ng-demo-165" / "experiments" / "ac-load-step-100w.json"
    experiment = ExperimentRun.model_validate(json.loads(path.read_text(encoding="utf-8")))
    assert experiment.status == "PLANNED"
    assert len(experiment.load_schedule) == 3
    assert sum(stage.duration_s for stage in experiment.load_schedule) == 1140
    assert experiment.load_schedule[1].commanded_load_power_w == 100


def test_measurement_plan_signals_map_to_canonical_variable_catalog():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    catalog = json.loads((root / "data" / "catalogs" / "telemetry_variable_catalog.json").read_text(encoding="utf-8"))
    canonical_ids = {item["variable_id"] for item in catalog["variables"]}
    baseline = json.loads((root / "data" / "reference_cases" / "ng-demo-165" / "device_selection_baseline.json").read_text(encoding="utf-8"))
    required_signals = {
        signal
        for stream in baseline["experimental_load_test"]["measurement_plan"]
        for signal in stream["canonical_variable_ids"]
    }
    assert required_signals <= canonical_ids


def test_telemetry_rejects_non_utc_offsets():
    payload = {
        "tenant_id": "demo-tenant", "project_id": "ese-demo", "site_id": "lab-peru-01",
        "system_id": "NG-DEMO-165", "experiment_id": "EXP-1", "run_id": "RUN-1",
        "observation_id": "OBS-1", "timestamp_utc": "2026-12-13T12:00:00+05:00",
        "asset_id": "MTR-AC-001", "signal_id": "active-power",
        "variable_id": "ac_active_power_w", "value": 100.0, "unit": "W", "origin": "MEASURED",
    }
    with pytest.raises(ValidationError, match="UTC"):
        TelemetryObservation.model_validate(payload)


def test_telemetry_accepts_categorical_operating_states():
    observation = TelemetryObservation.model_validate({
        "tenant_id": "demo-tenant", "project_id": "ese-demo", "site_id": "lab-peru-01",
        "system_id": "NG-DEMO-165", "experiment_id": "EXP-1", "run_id": "RUN-1",
        "observation_id": "OBS-STATE-1", "timestamp_utc": "2026-12-13T12:00:00Z",
        "asset_id": "MPPT-001", "signal_id": "vendor-register-0x3200",
        "variable_id": "controller_state", "value": "MPPT_BULK", "unit": "1",
        "origin": "MEASURED", "instrument_model": "EPEVER XTRA",
    })
    assert observation.value == "MPPT_BULK"



def test_telemetry_variable_catalog_has_unique_ids_and_valid_equation_refs():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    catalog = json.loads((root / "data" / "catalogs" / "telemetry_variable_catalog.json").read_text(encoding="utf-8"))
    formulas = json.loads((root / "data" / "catalogs" / "formula_catalog.json").read_text(encoding="utf-8"))
    variable_ids = [item["variable_id"] for item in catalog["variables"]]
    formula_ids = {item["id"] for item in formulas["formulas"]}
    assert len(variable_ids) == len(set(variable_ids))
    assert all(set(item["equation_refs"]) <= formula_ids for item in catalog["variables"])
