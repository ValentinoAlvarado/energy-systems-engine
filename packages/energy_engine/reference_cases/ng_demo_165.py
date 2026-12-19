"""Deterministic reference calculations; no dynamic simulation is implied."""
from __future__ import annotations

from typing import Any

from energy_engine.physics.pv.solar_equations import pv_mpp_power
from energy_engine.physics.storage.battery_equations import battery_module_nominal_energy_kwh


def run_reference_calculations(fixture: dict[str, Any]) -> dict[str, Any]:
    if fixture["case_id"] != "NG-DEMO-165":
        raise ValueError("fixture case_id must be NG-DEMO-165")
    if fixture["baseline_status"] != "ENGINEERING_APPROVED_FOR_CONTROLLED_BENCH_TEST":
        raise ValueError("fixture must identify the approved Rev.B controlled-bench baseline")
    module = fixture["reference_inputs"]["pv_module"]
    battery = fixture["reference_inputs"]["battery"]
    p_mpp = pv_mpp_power(module["vmp_v"], module["imp_a"])
    e_nom = battery_module_nominal_energy_kwh(battery["nominal_voltage_v"], battery["capacity_ah"])
    stages = fixture["experiment"]["load_schedule"]
    load_energy_wh = sum(
        float(stage["commanded_load_power_w"]) * float(stage["duration_s"]) / 3600.0
        for stage in stages
    )
    return {
        "calculation_set": "NG-DEMO-165-REFERENCE-CALCULATIONS",
        "calculation_version": "1.0.0",
        "case_id": fixture["case_id"],
        "baseline_git_blob_sha": fixture["baseline_source"]["git_blob_sha"],
        "experiment_id": fixture["experiment"]["experiment_id"],
        "run_id": fixture["experiment"]["run_id"],
        "status": "CALCULATED_REFERENCE_NOT_EXPERIMENTAL",
        "results": {
            "pv_mpp_from_tabulated_vmp_imp_w": {
                "value": p_mpp, "unit": "W", "equation": "Pmp = Vmp * Imp",
                "input_status": "DISTRIBUTOR_DATASHEET_VALUES_OEM_CONFIRMATION_PENDING",
            },
            "battery_nominal_energy_kwh": {
                "value": e_nom, "unit": "kWh", "equation": "Enom = Vnom * Cnom / 1000",
                "input_status": "ESE_REVB_SELECTED_ASSET_OEM_REVIEWED_INSTALLATION_NOT_VERIFIED",
            },
            "scheduled_ac_load_energy_wh": {
                "value": load_energy_wh, "unit": "Wh",
                "equation": "E = sum(Pstage * duration_stage / 3600)",
                "input_status": "PLANNED_COMMAND_PROFILE_NOT_MEASURED_ENERGY",
            },
        },
        "limitations": [
            "No SimulationRunner call; runner.py still raises NotImplementedError.",
            "No dynamic battery, MPPT, inverter, irradiance, thermal or control simulation.",
            "PV Vmp/Imp values originate from distributor documentation; OEM confirmation remains pending.",
            "The 100 W load schedule is planned, not executed; no measured energy is represented.",
            "No experimental data, calibration, SIL, HIL, physical validation or regulatory compliance is claimed.",
        ],
    }
