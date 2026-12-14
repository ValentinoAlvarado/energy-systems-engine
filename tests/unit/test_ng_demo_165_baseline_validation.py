from __future__ import annotations

import json

import pytest
from pathlib import Path

from energy_engine.selection.system_validation import evaluate_system_engineering_readiness


_SELECTED_REFERENCE_ASSETS = {
    "PV-MOD-001", "MPPT-001", "BESS-001", "INV-001", "MTR-AC-001", "LOAD-AC-001",
    "PV-CABLE-PAIR-001", "BATT-CABLE-001", "BAT-FUSE-001", "BAT-MCB-001",
    "BAT-DISC-001", "DC-BUSBAR-001", "AC-BOARD-001", "AC-CABLE-PAIR-001", "AC-MCB-001",
}

_COMPONENT_TYPE = {
    "pv_module": "pv_module",
    "solar_charge_controller_mppt": "mppt_controller",
    "battery": "battery",
    "inverter_dc_ac": "inverter",
    "ac_energy_meter": "ac_meter",
    "electrical_load": "electrical_load",
    "cable": "cable",
    "dc_fuse": "dc_fuse",
    "circuit_breaker": "circuit_breaker",
    "disconnect_switch": "disconnect_switch",
    "busbar": "busbar",
    "distribution_board": "distribution_board",
}


def _reference_case():
    root = Path(__file__).resolve().parents[2]
    path = root / "data" / "reference_cases" / "ng-demo-165" / "device_selection_baseline.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _selected_components(baseline):
    selected = {}
    for asset in baseline["selected_assets"]:
        if asset["asset_id"] not in _SELECTED_REFERENCE_ASSETS:
            continue
        selected[asset["asset_id"]] = {
            "component_id": asset["asset_id"],
            "component_type_id": _COMPONENT_TYPE[asset["category"]],
            "manufacturer": asset.get("manufacturer"),
            "model": asset.get("model"),
            "quantity": int(asset.get("quantity", 1) or 1),
            "attributes": [
                {
                    "name": row["name"],
                    "value": row.get("value"),
                    "unit": row.get("unit"),
                    "verification_status": row.get("verification_status", "UNKNOWN"),
                    "provenance": row.get("provenance") or {},
                }
                for row in asset.get("reference_attributes", [])
            ],
        }
    return selected


def _check(report, check_id):
    return next(item for item in report["checks"] if item["check_id"] == check_id)


def test_ng_demo_165_reference_ratings_are_numerically_coherent():
    baseline = _reference_case()
    assets = {row["asset_id"]: row for row in baseline["selected_assets"]}
    pv = {row["name"]: row["value"] for row in assets["PV-MOD-001"]["reference_attributes"]}
    battery = assets["BESS-001"]["declared_project_rating"]
    mppt = {row["name"]: row["value"] for row in assets["MPPT-001"]["reference_attributes"]}

    assert pv["vmp_v"] * pv["imp_a"] == pytest.approx(165.0545)
    assert battery["nominal_voltage_v"] * battery["nominal_capacity_ah"] / 1000 == pytest.approx(1.28)
    assert mppt["pv_input_current_max_a"] == 20
    assert mppt["pv_array_power_max_at_12v_w"] == 780
    assert mppt["pv_array_power_max_at_24v_w"] == 1560
    assert mppt["pv_rated_charge_power_max_at_12v_w"] == 260
    assert mppt["pv_rated_charge_power_max_at_24v_w"] == 520


def test_ng_demo_165_release_report_uses_test_load_and_holds_missing_design_evidence():
    baseline = _reference_case()
    components = _selected_components(baseline)
    report = evaluate_system_engineering_readiness(
        selected_components=components,
        values={},
        country="PE",
    )

    load_check = _check(report, "INV-CONTINUOUS-LOAD")
    assert "100 W" in load_check["message"]
    assert "500 W" in load_check["message"]
    assert "2000" not in load_check["message"]

    assert _check(report, "MPPT-ISC-LIMIT")["status"] == "HOLD"
    assert _check(report, "MPPT-PV-ARRAY-POWER")["status"] == "HOLD"
    assert _check(report, "MPPT-RATED-CHARGE-POWER")["status"] == "HOLD"
    assert _check(report, "PE-OEM-MINIMUM-SECTION")["status"] == "HOLD"
    assert _check(report, "PROT-BATTERY-FAST-FUSE")["status"] == "HOLD"
    assert _check(report, "INV-AC-NEUTRAL-GROUND-BOND")["status"] == "HOLD"
    assert report["release_allowed"] is False


def test_ng_demo_165_15_mm2_pe_catalogue_candidate_is_below_inverter_oem_minimum():
    baseline = _reference_case()
    assets = {row["asset_id"]: row for row in baseline["selected_assets"]}
    inverter = {row["name"]: row["value"] for row in assets["INV-001"]["reference_attributes"]}
    pe = {row["name"]: row["value"] for row in assets["PE-CABLE-CAND-001"]["reference_attributes"]}

    assert inverter["protective_ground_min_section_mm2"] == 4
    assert pe["conductor_cross_section_mm2"] == 1.5
    assert pe["conductor_cross_section_mm2"] < inverter["protective_ground_min_section_mm2"]
    assert "no apto" in assets["PE-CABLE-CAND-001"]["notes"].lower()
