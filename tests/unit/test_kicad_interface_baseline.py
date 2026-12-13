from __future__ import annotations

import json
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
BASELINE = (
    REPOSITORY_ROOT
    / "data"
    / "reference_cases"
    / "ng-demo-165"
    / "device_selection_baseline.json"
)


def _assets() -> dict[str, dict]:
    payload = json.loads(BASELINE.read_text(encoding="utf-8"))
    return {asset["asset_id"]: asset for asset in payload["selected_assets"]}


def test_reference_case_has_five_selected_equipment_records() -> None:
    assets = _assets()
    assert set(assets) == {"PV-MOD-001", "MPPT-001", "BESS-001", "INV-001", "MTR-AC-001"}


def test_epever_devices_share_compatible_modbus_segment_with_unique_ids() -> None:
    assets = _assets()
    mppt = assets["MPPT-001"]["connectivity_profiles"][0]
    inverter = next(
        profile for profile in assets["INV-001"]["connectivity_profiles"]
        if profile["profile_id"] == "NG165-INV-001-COMM-01"
    )
    assert mppt["bus_segment"] == inverter["bus_segment"] == "EPEVER_RS485_115200"
    assert mppt["serial_configuration"]["protocol"] == "Modbus RTU"
    assert inverter["serial_configuration"]["protocol"] == "Modbus RTU"
    assert mppt["serial_configuration"]["baud_rate_bps"] == 115200
    assert inverter["serial_configuration"]["baud_rate_bps"] == 115200
    assert mppt["serial_configuration"]["default_slave_address"] == 1
    assert inverter["serial_configuration"]["default_slave_address"] == 3
    assert mppt["serial_configuration"]["default_slave_address"] != inverter["serial_configuration"]["default_slave_address"]


def test_eastron_uses_a_separate_serial_segment() -> None:
    assets = _assets()
    meter = assets["MTR-AC-001"]["connectivity_profiles"][0]
    mppt = assets["MPPT-001"]["connectivity_profiles"][0]
    assert meter["bus_segment"] == "EASTRON_RS485_9600"
    assert meter["bus_segment"] != mppt["bus_segment"]
    assert meter["serial_configuration"]["baud_rate_bps"] == 9600
    assert meter["serial_configuration"]["default_slave_address"] == 1
    assert "9 = RS485 B-" in meter["evidence_text"] or "terminal 9 B-" in meter["evidence_text"]


def test_litech_bms_interface_remains_held_until_pinout_is_published() -> None:
    assets = _assets()
    battery = assets["BESS-001"]
    profile = next(
        profile for profile in battery["connectivity_profiles"]
        if profile["profile_id"] == "NG165-BESS-001-COMM-01"
    )
    assert profile["verification_status"] == "UNVERIFIED"
    assert profile["telemetry_points"] == []
    assert "pinout" in profile["evidence_text"].lower()
