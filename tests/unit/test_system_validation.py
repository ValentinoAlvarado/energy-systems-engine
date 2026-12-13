from __future__ import annotations

from energy_engine.selection.system_validation import evaluate_system_engineering_readiness


def _component(component_type: str, *, manufacturer: str = "Example", model: str = "INV-1", quantity: int = 1):
    return {
        "component_id": f"{component_type}-001",
        "component_type_id": component_type,
        "manufacturer": manufacturer,
        "model": model,
        "quantity": quantity,
        "record_status": "REGISTERED_UNVERIFIED",
        "attributes": [],
        "connectivity_profiles": [],
    }


def _check(report, check_id: str):
    return next(item for item in report["checks"] if item["check_id"] == check_id)


def test_inverter_topology_is_independent_of_pv_string_count():
    components = {
        "pv": _component("pv_module", manufacturer="CSUN", model="CSUN-165"),
        "inverter": _component("inverter", manufacturer="EPEVER", model="IP500-12-Plus"),
    }
    values = {
        "series_module_count": {"value": 2, "unit": "—", "verification_status": "USER_DECLARED"},
        "parallel_string_count": {"value": 4, "unit": "—", "verification_status": "USER_DECLARED"},
        "inverter_units_series_count": {"value": 1, "unit": "—", "verification_status": "USER_DECLARED"},
        "inverter_units_parallel_count": {"value": 1, "unit": "—", "verification_status": "USER_DECLARED"},
        "inverter_total_unit_count": {"value": 1, "unit": "—", "verification_status": "USER_DECLARED"},
    }
    report = evaluate_system_engineering_readiness(
        selected_components=components,
        values=values,
    )
    assert _check(report, "ARCH-TOPOLOGY-INDEPENDENCE")["status"] == "PASS"
    assert _check(report, "INV-SINGLE-STANDALONE")["status"] == "PASS"


def test_ip500_multiple_units_are_a_demonstrated_oem_failure():
    components = {
        "inverter": _component(
            "inverter",
            manufacturer="EPEVER",
            model="IP500-12-Plus",
            quantity=2,
        )
    }
    values = {
        "inverter_units_series_count": {"value": 1, "unit": "—"},
        "inverter_units_parallel_count": {"value": 2, "unit": "—"},
        "inverter_total_unit_count": {"value": 2, "unit": "—"},
    }
    report = evaluate_system_engineering_readiness(
        selected_components=components,
        values=values,
    )
    assert _check(report, "INV-IPOWER-PLUS-STANDALONE")["status"] == "FAIL"
    assert report["overall_status"] == "FAIL"
    assert report["release_allowed"] is False


def test_generic_multiple_inverter_parallel_remains_hold_without_oem_permission():
    components = {
        "inverter": _component("inverter", manufacturer="Generic", model="INV-PAR-READY", quantity=2)
    }
    values = {
        "inverter_units_series_count": {"value": 1, "unit": "—"},
        "inverter_units_parallel_count": {"value": 2, "unit": "—"},
        "inverter_total_unit_count": {"value": 2, "unit": "—"},
    }
    report = evaluate_system_engineering_readiness(
        selected_components=components,
        values=values,
    )
    assert _check(report, "INV-PARALLEL-OEM-PERMISSION")["status"] == "HOLD"


def test_numeric_candidate_without_engineering_review_cannot_pass_voltage_gate():
    components = {
        "pv": _component("pv_module", manufacturer="CSUN", model="CSUN-165"),
        "mppt": _component("mppt_controller", manufacturer="EPEVER", model="XTRA2210N-XDS2"),
    }
    unreviewed = {
        "value": 90.0,
        "unit": "V",
        "verification_status": "VERIFIED_FROM_SOURCE",
        "provenance": {
            "source_url": "https://example.invalid/datasheet.pdf",
            "source_location": "Table 1",
            "reviewed_by_engineering": False,
        },
    }
    report = evaluate_system_engineering_readiness(
        selected_components=components,
        values={
            "string_voc_cold_v": unreviewed,
            "pv_input_voltage_max_v": {**unreviewed, "value": 100.0},
        },
    )
    assert _check(report, "PV-MPPT-ABSOLUTE-VOLTAGE")["status"] == "HOLD"


def test_missing_protection_and_cabling_are_release_holds_not_silent_passes():
    report = evaluate_system_engineering_readiness(
        selected_components={},
        values={},
    )
    for check_id in (
        "CABLE-AMPACITY-DROP-FAULT",
        "PROT-DC-OVERCURRENT",
        "PROT-AC-OVERCURRENT",
        "PROT-ISOLATION",
        "PROT-SPD",
        "PROT-EARTHING",
        "PROT-RCD",
    ):
        assert _check(report, check_id)["status"] == "HOLD"
    assert report["release_allowed"] is False
    assert report["counts"]["HOLD"] > 0


def test_peru_normative_gate_requires_project_jurisdiction_and_clause_mapping():
    report = evaluate_system_engineering_readiness(
        selected_components={},
        values={},
        country="PE",
    )
    gate = _check(report, "NORM-PE-NTP-IEC-60364-7-712-2025")
    assert gate["status"] == "HOLD"
    assert "matriz requisito" in gate["message"].lower()


def test_empty_project_cannot_pass_oem_identity_or_commercial_bom():
    report = evaluate_system_engineering_readiness(
        selected_components={},
        values={},
    )
    assert _check(report, "EVIDENCE-EXACT-MPN-REVISION")["status"] == "HOLD"
    assert _check(report, "BIZ-COMMERCIAL-BOM")["status"] == "HOLD"
    assert report["release_allowed"] is False


def test_conflicted_direct_value_is_not_replaced_by_component_attribute():
    from energy_engine.selection.system_validation import _lookup

    components = {
        "inv": {
            "component_type_id": "inverter",
            "attributes": [{
                "name": "dc_input_voltage_min_v",
                "value": 10.8,
                "unit": "V",
                "verification_status": "VERIFIED_FROM_SOURCE",
            }],
        }
    }
    resolved = _lookup(
        "dc_input_voltage_min_v",
        {"dc_input_voltage_min_v": {
            "value": None,
            "unit": "V",
            "verification_status": "CONFLICT",
        }},
        components,
        {"inverter"},
    )
    assert resolved["value"] is None
    assert resolved["verification_status"] == "CONFLICT"


def test_parallel_permission_rejects_non_integer_or_invalid_maximum_units():
    components = {
        "inverter": {
            **_component("inverter", manufacturer="Generic", model="INV-PAR-READY", quantity=2),
            "topology_permissions": {
                "parallel": {
                    "supported": True,
                    "source_reference": "OEM Manual",
                    "source_revision": "A",
                    "source_location": "Section 5",
                    "evidence_text": "Parallel supported",
                    "reviewed_by_engineering": True,
                    "maximum_units": 2.5,
                }
            },
        }
    }
    values = {
        "inverter_units_series_count": {"value": 1, "unit": "—"},
        "inverter_units_parallel_count": {"value": 2, "unit": "—"},
        "inverter_total_unit_count": {"value": 2, "unit": "—"},
    }
    report = evaluate_system_engineering_readiness(
        selected_components=components,
        values=values,
    )
    assert _check(report, "INV-PARALLEL-OEM-PERMISSION")["status"] == "HOLD"

