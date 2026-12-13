"""Versioned experiment and telemetry contracts for scalable ESE deployments."""
from __future__ import annotations

import math
from datetime import timedelta
from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

TelemetryOrigin = Literal["MEASURED", "CALCULATED", "INFERRED", "ASSUMED", "SYNTHETIC"]
TelemetryQuality = Literal["VALID", "SUSPECT", "INVALID", "ESTIMATED", "UNREVIEWED"]
ExperimentStatus = Literal["DRAFT", "PLANNED", "RUNNING", "COMPLETED", "ABORTED", "INVALIDATED"]


class LoadCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stage_id: str = Field(min_length=1)
    stage_order: int = Field(ge=1)
    duration_s: float = Field(gt=0)
    commanded_load_power_w: float = Field(ge=0)
    load_asset_id: str | None = None
    command_method: str = "MANUAL"
    purpose: str | None = None
    notes: str | None = None

    @field_validator("duration_s", "commanded_load_power_w")
    @classmethod
    def finite_numeric(cls, value: float) -> float:
        if not math.isfinite(float(value)):
            raise ValueError("numeric value must be finite")
        return float(value)


class MeasurementStreamPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    asset_id: str = Field(min_length=1)
    instrument_model: str | None = None
    canonical_variable_ids: list[str] = Field(min_length=1)
    status: Literal["READY", "VARIANT_PENDING", "REGISTER_MAP_PENDING", "INSTRUMENT_NOT_SELECTED", "CALIBRATION_PENDING"] = "REGISTER_MAP_PENDING"
    expected_sample_interval_s: float | None = Field(default=None, gt=0)
    verified_sample_interval_s: float | None = Field(default=None, gt=0)
    calibration_id: str | None = None
    notes: str | None = None


class ExperimentRun(BaseModel):
    """A reproducible run tied to one tenant, site, system and design revision."""
    model_config = ConfigDict(extra="forbid")
    schema_version: str = "1.0.0"
    tenant_id: str = Field(min_length=1)
    project_id: str = Field(min_length=1)
    site_id: str = Field(min_length=1)
    system_id: str = Field(min_length=1)
    experiment_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    status: ExperimentStatus = "PLANNED"
    system_design_revision: str = Field(min_length=1)
    started_at_utc: AwareDatetime | None = None
    ended_at_utc: AwareDatetime | None = None
    load_schedule: list[LoadCommand] = Field(min_length=1)
    measurement_plan: list[MeasurementStreamPlan] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    notes: str | None = None

    @field_validator("started_at_utc", "ended_at_utc")
    @classmethod
    def timestamps_must_be_utc(cls, value):
        if value is not None and value.utcoffset() != timedelta(0):
            raise ValueError("timestamps must be normalized to UTC")
        return value

    @model_validator(mode="after")
    def validate_run_interval(self) -> "ExperimentRun":
        if self.started_at_utc and self.ended_at_utc and self.ended_at_utc <= self.started_at_utc:
            raise ValueError("ended_at_utc must be later than started_at_utc")
        orders = [stage.stage_order for stage in self.load_schedule]
        if len(orders) != len(set(orders)):
            raise ValueError("load_schedule stage_order values must be unique")
        return self


class TelemetryObservation(BaseModel):
    """One timestamped observation with its unit, quality and measurement lineage."""
    model_config = ConfigDict(extra="forbid")
    schema_version: str = "1.0.0"
    tenant_id: str = Field(min_length=1)
    project_id: str = Field(min_length=1)
    site_id: str = Field(min_length=1)
    system_id: str = Field(min_length=1)
    experiment_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    observation_id: str = Field(min_length=1)
    timestamp_utc: AwareDatetime
    asset_id: str = Field(min_length=1)
    signal_id: str = Field(min_length=1)
    variable_id: str = Field(min_length=1)
    value: float | str | bool
    unit: str = Field(min_length=1)
    origin: TelemetryOrigin
    quality: TelemetryQuality = "UNREVIEWED"
    uncertainty_abs: float | None = Field(default=None, ge=0)
    sample_interval_s: float | None = Field(default=None, gt=0)
    aggregation_window_s: float | None = Field(default=None, gt=0)
    instrument_model: str | None = None
    instrument_serial: str | None = None
    calibration_id: str | None = None
    time_sync_status: Literal["SYNCED_UTC", "HOST_CLOCK_UNVERIFIED", "UNSYNCED", "UNKNOWN"] = "UNKNOWN"
    provenance: dict[str, Any] = Field(default_factory=dict)
    quality_flags: list[str] = Field(default_factory=list)

    @field_validator("timestamp_utc")
    @classmethod
    def timestamp_must_be_utc(cls, value):
        if value.utcoffset() != timedelta(0):
            raise ValueError("timestamp_utc must be normalized to UTC")
        return value

    @field_validator("value")
    @classmethod
    def validate_value(cls, value: float | str | bool) -> float | str | bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            if not value.strip():
                raise ValueError("categorical telemetry values cannot be empty")
            return value
        if not math.isfinite(float(value)):
            raise ValueError("numeric telemetry values must be finite")
        return float(value)

    @model_validator(mode="after")
    def validate_origin_quality(self) -> "TelemetryObservation":
        if self.origin == "MEASURED" and not self.instrument_model and not self.provenance:
            raise ValueError("measured observations require instrument or provenance details")
        if self.origin == "SYNTHETIC" and self.quality == "VALID":
            raise ValueError("synthetic observations cannot be labelled VALID measured data")
        return self
