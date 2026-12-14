from __future__ import annotations

import json
from pathlib import Path

import pytest

from energy_engine.selection.system_validation import evaluate_system_engineering_readiness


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
    "grounding_conductor": "grounding_conductor",
    "terminal_block": "terminal_block",
}


def _reference_case():
    root = Path(__file__).resolve().parents[2]
    path = root / "data" / "reference_cases" / "ng-demo-165" / "device_selection_baseline.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _selected_components(baseline):
    selected = {}
    approved = set(baseline["engineering_approval_register"]["approved_assets"])
    for asset in baseline["selected_assets"]:
        if asset["asset_id"] not in approved:
            continue
        selected[asset["asset_id"]] = {
            "component_id": asset["asset_id"],
            "component_type_id": _COMPONENT_TYPE[asset["category"]],
            "manufacturer": asset.get("manufacturer"),
            "model": asset.get("model"),
            "applicable_slots": list(asset.get("applicable_slots") or []),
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


def _reference_values():
    # Controlled STC reference case only. These are not product defaults or field
    # weather assumptions; any changed test condition must replace these values.
    provenance = {
        "source_url": "docs/engineering/ng-demo-165-validation-status.md",
        "source_location": "Revision B, controlled 1S1P bench reference inputs",
        "reviewed_by_engineering": True,
    }
    return {
        "series_module_count": {"value": 1, "unit": "—", "verification_status": "USER_DECLARED"},
        "parallel_string_count": {"value": 1, "unit": "—", "verification_status": "USER_DECLARED"},
        "array_isc_a": {"value": 9.15, "unit": "A", "verification_status": "CALCULATED"},
        "pv_dc_power_estimate_w": {"value": 165, "unit": "W", "verification_status": "CALCULATED"},
        "battery_fuse_distance_from_battery_mm": {
            "value": 100, "unit": "mm", "verification_status": "VERIFIED_FROM_SOURCE",
            "provenance": provenance,
        },
        "ac_neutral_ground_bond_present": {
            "value": 0, "unit": "—", "verification_status": "VERIFIED_FROM_SOURCE",
            "provenance": provenance,
        },
    }


def _check(report, check_id):
    return next(item for item in report["checks"] if item["check_id"] == check_id)


def test_ng_demo_165_reference_ratings_and_mppt_limits_are_numerically_coherent():
    baseline = _reference_case()
    assets = {row["asset_id"]: row for row in baseline["selected_assets"]}
    pv = {row["name"]: row["value"] for row in assets["PV-MOD-001"]["reference_attributes"]}
    battery = {row["name"]: row["value"] for row in assets["BESS-001"]["reference_attributes"]}
    mppt = {row["name"]: row["value"] for row in assets["MPPT-001"]["reference_attributes"]}

    assert pv["vmp_v"] * pv["imp_a"] == pytest.approx(165.0545)
    assert battery["battery_voltage_nominal_v"] * battery["battery_capacity_ah"] / 1000 == pytest.approx(1.28)
    assert battery["battery_charge_current_recommended_a"] == 30
    assert battery["battery_charge_current_max_a"] == 100
    assert battery["battery_discharge_current_recommended_a"] == 50
    assert battery["discharge_current_max_a"] == 200
    assert battery["battery_voltage_end_of_discharge_v"] == pytest.approx(11.2)
    battery_asset = next(row for row in assets["BESS-001"]["reference_attributes"] if row["name"] == "battery_terminal_torque_nm")
    assert battery_asset["value"] == 14
    assert "Rev.04 (10/2026)" in battery_asset["provenance"]["source_location"]
    assert battery_asset["provenance"]["reviewed_by_engineering"] is True
    assert mppt["pv_input_current_max_a"] == 20
    assert mppt["pv_array_power_max_at_12v_w"] == 390
    assert mppt["pv_array_power_max_at_24v_w"] == 780
    assert mppt["pv_input_power_max_at_12v_w"] == 260
    assert mppt["pv_input_power_max_at_24v_w"] == 520
    assert mppt["pv_rated_charge_power_max_at_12v_w"] == 260
    assert mppt["pv_rated_charge_power_max_at_24v_w"] == 520


def test_ng_demo_165_approved_register_contains_all_selected_power_assets():
    baseline = _reference_case()
    register = baseline["engineering_approval_register"]
    approved = set(register["approved_assets"])
    selected = {row["asset_id"]: row for row in baseline["selected_assets"]}

    assert baseline["baseline_status"] == "ENGINEERING_APPROVED_FOR_CONTROLLED_BENCH_TEST"
    assert register["revision"] == "B"
    assert register["approval_decision"] == "APPROVED_FOR_CONTROLLED_BENCH_TEST"
    assert len(approved) == 18
    assert approved == set(selected)
    assert all(
        selected[asset_id]["engineering_approval_status"] == "APPROVED_FOR_CONTROLLED_BENCH_TEST"
        for asset_id in approved
    )
    assert selected["BESS-001"]["manufacturer"] == "Victron Energy"
    assert selected["BAT-FUSE-001"]["product_code"] == "TJN100 + TM30100-1CR"
    assert selected["PE-CABLE-001"]["reference_attributes"][0]["value"] == 4
    assert selected["PV-DISC-001"]["model"].startswith("SI32-PEL64R-2")


def test_ng_demo_165_material_replacements_are_explicit_and_legacy_candidates_rejected():
    baseline = _reference_case()
    selected = {row["asset_id"]: row for row in baseline["selected_assets"]}
    rejected = {row["asset_id"]: row for row in baseline["rejected_assets"]}

    assert "PE-CABLE-CAND-001" not in selected
    assert "PE-CABLE-CAND-001" in rejected
    assert selected["PE-CABLE-001"]["model"] == "H07V-K 1G4 mm² verde/amarillo"
    assert selected["BATT-CABLE-001"]["reference_attributes"][0]["value"] == 16
    assert selected["BAT-FUSE-001"]["model"].startswith("TJN100 Class T very fast-acting")
    assert "TM30100-1CR" in selected["BAT-FUSE-001"]["model"]
    assert "2300" in selected["DC-BUSBAR-001"]["product_code"]


def test_ng_demo_165_reference_electrical_gates_pass_with_approved_equipment_and_bench_conditions():
    baseline = _reference_case()
    components = _selected_components(baseline)
    equations = [
        {"equation_id": "EQ-PV-005", "status": "PASS", "value": 9.15, "output": "array_isc_a"},
        {"equation_id": "EQ-PV-006", "status": "PASS", "value": 165, "output": "pv_dc_power_estimate_w"},
        {"equation_id": "EQ-MPPT-002", "status": "PASS", "value": 20, "output": "mppt_battery_charge_current_a"},
    ]
    report = evaluate_system_engineering_readiness(
        selected_components=components,
        values=_reference_values(),
        equations=equations,
        country="PE",
    )

    load_check = _check(report, "INV-CONTINUOUS-LOAD")
    assert "100 W" in load_check["message"]
    assert "500 W" in load_check["message"]
    assert "2000" not in load_check["message"]

    assert _check(report, "MPPT-ISC-LIMIT")["status"] == "PASS"
    assert _check(report, "MPPT-PV-ARRAY-POWER")["status"] == "PASS"
    assert _check(report, "MPPT-PV-INPUT-POWER")["status"] == "PASS"
    assert _check(report, "MPPT-RATED-CHARGE-POWER")["status"] == "PASS"
    assert _check(report, "PE-OEM-MINIMUM-SECTION")["status"] == "PASS"
    assert _check(report, "PROT-BATTERY-FAST-FUSE")["status"] == "PASS"
    assert _check(report, "INV-AC-NEUTRAL-GROUND-BOND")["status"] == "PASS"
