from __future__ import annotations

import pytest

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




def test_ac_load_demand_is_aggregated_from_all_selected_loads_and_quantities():
    from energy_engine.selection.system_validation import _aggregate_ac_load_power

    components = {
        "heater": {
            **_component("electrical_load", model="HEATER-200W", quantity=2),
            "attributes": [{"name": "rated_power_w", "value": 200, "unit": "W", "verification_status": "VERIFIED_FROM_OEM"}],
        },
        "pump": {
            **_component("pump", model="PUMP-150W", quantity=1),
            "attributes": [{"name": "rated_power_w", "value": 150, "unit": "W", "verification_status": "VERIFIED_FROM_OEM"}],
        },
    }
    result = _aggregate_ac_load_power(components, {})
    assert result["value"] == 550
    assert result["load_count"] == 2
    assert {item["coincident_power_w"] for item in result["loads"]} == {400, 150}


def test_explicit_scenario_demand_overrides_catalogue_sum_without_fixed_power_default():
    from energy_engine.selection.system_validation import _aggregate_ac_load_power

    components = {
        "lamp": {
            **_component("electrical_load", model="TEST-LAMP-100W"),
            "attributes": [{"name": "rated_power_w", "value": 100, "unit": "W"}],
        }
    }
    result = _aggregate_ac_load_power(
        components,
        {"ac_load_power_w": {"value": 137.5, "unit": "W", "verification_status": "USER_DECLARED"}},
    )
    assert result["value"] == 137.5
    assert result["source"] == "PROJECT_SCENARIO_INPUT"


def test_ac_load_aggregation_holds_when_any_selected_load_has_no_power_rating():
    from energy_engine.selection.system_validation import _aggregate_ac_load_power

    components = {
        "known": {
            **_component("electrical_load", model="KNOWN-100W"),
            "component_id": "LOAD-KNOWN-001",
            "attributes": [{"name": "rated_power_w", "value": 100, "unit": "W"}],
        },
        "unknown": {
            **_component("electrical_load", model="UNRATED-LOAD"),
            "component_id": "LOAD-UNKNOWN-001",
        },
    }
    result = _aggregate_ac_load_power(components, {})
    assert result["value"] is None
    assert result["verification_status"] == "INCOMPLETE_LOAD_SET"
    assert "UNRATED-LOAD" in result["missing"]


def test_mppt_input_current_gate_uses_continuous_pv_input_current_not_one_second_peak():
    components = {
        "mppt": {
            **_component("mppt_controller", manufacturer="EPEVER", model="XTRA2210N-XDS2"),
            "attributes": [{
                "name": "pv_input_current_max_a",
                "value": 20,
                "unit": "A",
                "verification_status": "VERIFIED_FROM_SOURCE",
                "provenance": {
                    "source_url": "https://www.epever.com/upload/file/1811/XTRA-SMS-EL-V1.3.pdf",
                    "source_location": "§2.3, Max. PV input current, XTRA2210N, p. 8",
                    "reviewed_by_engineering": True,
                },
            }],
        }
    }
    report = evaluate_system_engineering_readiness(
        selected_components=components,
        values={"array_isc_a": {"value": 9.15, "unit": "A", "verification_status": "CALCULATED"}},
        equations=[{"equation_id": "EQ-PV-005", "status": "PASS"}],
    )
    assert _check(report, "MPPT-ISC-LIMIT")["status"] == "PASS"


def test_xtra2210n_array_power_limit_is_separate_from_rated_charge_power():
    reviewed = {
        "verification_status": "VERIFIED_FROM_SOURCE",
        "provenance": {
            "source_url": "https://www.epever.com/upload/file/1811/XTRA-SMS-EL-V1.3.pdf",
            "source_location": "XTRA-N manual, §2.2 and §6, XTRA2210N",
            "reviewed_by_engineering": True,
        },
    }
    components = {
        "mppt": {
            **_component("mppt_controller", manufacturer="EPEVER", model="XTRA2210N-XDS2"),
            "attributes": [
                {"name": "pv_array_power_max_at_12v_w", "value": 390, "unit": "W", **reviewed},
                {"name": "pv_input_power_max_at_12v_w", "value": 260, "unit": "W", **reviewed},
                {"name": "pv_rated_charge_power_max_at_12v_w", "value": 260, "unit": "W", **reviewed},
            ],
        },
        "battery": {
            **_component("battery", manufacturer="Victron", model="BAT512110740"),
            "attributes": [{"name": "battery_voltage_nominal_v", "value": 12.8, "unit": "V"}],
        },
        "pv": {
            **_component("pv_module", manufacturer="CSUN", model="CSUN165-36M"),
            "attributes": [{
                "name": "maximum_power_w", "value": 165, "unit": "W",
                "verification_status": "VERIFIED_FROM_SOURCE",
                "provenance": {
                    "source_url": "https://example.com/csun165-datasheet.pdf",
                    "source_location": "CSUN165-36M, STC Pmax, page 1",
                    "reviewed_by_engineering": True,
                },
            }],
        },
    }
    report = evaluate_system_engineering_readiness(
        selected_components=components,
        values={
            "series_module_count": {"value": 1, "unit": "—"},
            "parallel_string_count": {"value": 1, "unit": "—"},
            "pv_dc_power_estimate_w": {"value": 165, "unit": "W"},
        },
    )
    assert _check(report, "MPPT-PV-ARRAY-POWER")["status"] == "PASS"
    assert _check(report, "MPPT-PV-INPUT-POWER")["status"] == "PASS"
    assert _check(report, "MPPT-RATED-CHARGE-POWER")["status"] == "PASS"




def test_ipower_plus_protective_earth_minimum_rejects_undersized_pe_candidate():
    components = {
        "inverter": {
            **_component("inverter", manufacturer="EPEVER", model="IP500-12-Plus"),
            "attributes": [{
                "name": "protective_ground_min_section_mm2",
                "value": 4,
                "unit": "mm²",
                "verification_status": "VERIFIED_FROM_SOURCE",
                "provenance": {
                    "source_url": "https://www.epever.com/wp-content/uploads/2021/09/IPower-Plus-Manual-EN-V3.4.pdf",
                    "source_location": "Safety instructions, protective grounding wire ≥4 mm², p. 2",
                    "reviewed_by_engineering": True,
                },
            }],
        },
        "pe": {
            **_component("grounding_conductor", manufacturer="RHONA", model="H07V-K 1.5 mm²"),
            "attributes": [{
                "name": "conductor_cross_section_mm2",
                "value": 1.5,
                "unit": "mm²",
                "verification_status": "VERIFIED_FROM_SOURCE",
                "provenance": {
                    "source_url": "https://rhona.pe/producto/294/cable-h07v-k.html",
                    "source_location": "RHONA SKU 290905, sección nominal 1.5 mm²",
                    "reviewed_by_engineering": True,
                },
            }],
        },
    }
    report = evaluate_system_engineering_readiness(selected_components=components, values={})
    check = _check(report, "PE-OEM-MINIMUM-SECTION")
    assert check["status"] == "FAIL"
    assert "1.5 mm² por debajo" in check["message"]



def test_mppt_array_above_rated_charge_power_is_warning_not_array_power_failure():
    reviewed = {
        "verification_status": "VERIFIED_FROM_SOURCE",
        "provenance": {
            "source_url": "https://www.epever.com/upload/file/1811/XTRA-SMS-EL-V1.3.pdf",
            "source_location": "XTRA-N manual, §2.2 and §6, XTRA2210N",
            "reviewed_by_engineering": True,
        },
    }
    components = {
        "mppt": {
            **_component("mppt_controller", manufacturer="EPEVER", model="XTRA2210N-XDS2"),
            "attributes": [
                {"name": "pv_array_power_max_at_12v_w", "value": 390, "unit": "W", **reviewed},
                {"name": "pv_input_power_max_at_12v_w", "value": 260, "unit": "W", **reviewed},
                {"name": "pv_rated_charge_power_max_at_12v_w", "value": 260, "unit": "W", **reviewed},
            ],
        },
        "battery": {
            **_component("battery", manufacturer="Victron", model="BAT512110740"),
            "attributes": [{"name": "battery_voltage_nominal_v", "value": 12.8, "unit": "V"}],
        },
        "pv": {
            **_component("pv_module", manufacturer="CSUN", model="CSUN165-36M"),
            "attributes": [{
                "name": "maximum_power_w", "value": 300, "unit": "W",
                "verification_status": "VERIFIED_FROM_SOURCE",
                "provenance": {
                    "source_url": "https://example.com/pv-300w-datasheet.pdf",
                    "source_location": "PV module Pmax, page 1",
                    "reviewed_by_engineering": True,
                },
            }],
        },
    }
    report = evaluate_system_engineering_readiness(
        selected_components=components,
        values={
            "series_module_count": {"value": 1, "unit": "—"},
            "parallel_string_count": {"value": 1, "unit": "—"},
            "pv_dc_power_estimate_w": {"value": 300, "unit": "W"},
        },
    )
    assert _check(report, "MPPT-PV-ARRAY-POWER")["status"] == "PASS"
    assert _check(report, "MPPT-PV-INPUT-POWER")["status"] == "WARNING"
    assert _check(report, "MPPT-RATED-CHARGE-POWER")["status"] == "WARNING"


def test_mppt_array_nameplate_above_1_5x_recommended_xtra2210n_limit_fails():
    reviewed = {
        "verification_status": "VERIFIED_FROM_SOURCE",
        "provenance": {
            "source_url": "https://www.epever.com/upload/file/1811/XTRA-SMS-EL-V1.3.pdf",
            "source_location": "XTRA-N manual, §2.2, XTRA2210N",
            "reviewed_by_engineering": True,
        },
    }
    components = {
        "mppt": {
            **_component("mppt_controller", manufacturer="EPEVER", model="XTRA2210N-XDS2"),
            "attributes": [{"name": "pv_array_power_max_at_12v_w", "value": 390, "unit": "W", **reviewed}],
        },
        "battery": {
            **_component("battery", manufacturer="Victron", model="BAT512110740"),
            "attributes": [{"name": "battery_voltage_nominal_v", "value": 12.8, "unit": "V"}],
        },
        "pv": {
            **_component("pv_module", manufacturer="CSUN", model="PV-410W"),
            "attributes": [{
                "name": "maximum_power_w", "value": 410, "unit": "W",
                "verification_status": "VERIFIED_FROM_SOURCE",
                "provenance": {
                    "source_url": "https://example.com/pv-410w-datasheet.pdf",
                    "source_location": "PV module Pmax, page 1",
                    "reviewed_by_engineering": True,
                },
            }],
        },
    }
    report = evaluate_system_engineering_readiness(
        selected_components=components,
        values={
            "series_module_count": {"value": 1, "unit": "—"},
            "parallel_string_count": {"value": 1, "unit": "—"},
            "pv_dc_power_estimate_w": {"value": 410, "unit": "W"},
        },
    )
    assert _check(report, "MPPT-PV-ARRAY-POWER")["status"] == "FAIL"




def test_ipower_battery_fast_fuse_gate_requires_fast_acting_mpn_and_150mm_placement():
    source = {
        "source_url": "https://www.epever.com/wp-content/uploads/2021/09/IPower-Plus-Manual-EN-V3.4.pdf",
        "source_location": "Wiring sequence, printed p. 26",
        "reviewed_by_engineering": True,
    }
    components = {
        "inverter": {
            **_component("inverter", manufacturer="EPEVER", model="IP500-12-Plus"),
            "attributes": [
                {
                    "name": "battery_fuse_fast_acting_required", "value": True, "unit": "—",
                    "verification_status": "VERIFIED_FROM_SOURCE", "provenance": source,
                },
                {
                    "name": "battery_fuse_max_distance_mm", "value": 150, "unit": "mm",
                    "verification_status": "VERIFIED_FROM_SOURCE", "provenance": source,
                },
                {
                    "name": "inverter_rated_input_current_a", "value": 40, "unit": "A",
                    "verification_status": "VERIFIED_FROM_SOURCE", "provenance": source,
                },
            ],
        },
        "battery_main_fuse": {
            **_component("dc_fuse", manufacturer="Example", model="FastFuse-100A"),
            "attributes": [
                {
                    "name": "rated_current_a", "value": 100, "unit": "A",
                    "verification_status": "VERIFIED_FROM_SOURCE",
                    "provenance": {
                        "source_url": "https://example.com/fuse-datasheet.pdf",
                        "source_location": "Rated current, table 1",
                        "reviewed_by_engineering": True,
                    },
                },
                {
                    "name": "fuse_fast_acting",
                    "value": True,
                    "unit": "—",
                    "verification_status": "VERIFIED_FROM_SOURCE",
                    "provenance": {
                        "source_url": "https://example.com/fuse-datasheet.pdf",
                        "source_location": "Time-current curve, page 2",
                        "reviewed_by_engineering": True,
                    },
                },
            ],
        },
    }
    distance = {
        "value": 120,
        "unit": "mm",
        "verification_status": "VERIFIED_FROM_SOURCE",
        "provenance": {
            "source_url": "https://example.com/installation-inspection.pdf",
            "source_location": "Photo and measured fuse-to-battery distance, page 1",
            "reviewed_by_engineering": True,
        },
    }
    report = evaluate_system_engineering_readiness(
        selected_components=components,
        values={"battery_fuse_distance_from_battery_mm": distance},
    )
    assert _check(report, "PROT-BATTERY-FAST-FUSE")["status"] == "PASS"


def test_ipower_battery_fuse_gate_fails_when_installation_exceeds_150mm():
    source = {
        "source_url": "https://www.epever.com/wp-content/uploads/2021/09/IPower-Plus-Manual-EN-V3.4.pdf",
        "source_location": "Wiring sequence, printed p. 26",
        "reviewed_by_engineering": True,
    }
    components = {
        "inverter": {
            **_component("inverter", manufacturer="EPEVER", model="IP500-12-Plus"),
            "attributes": [
                {
                    "name": "battery_fuse_fast_acting_required", "value": True, "unit": "—",
                    "verification_status": "VERIFIED_FROM_SOURCE", "provenance": source,
                },
                {
                    "name": "battery_fuse_max_distance_mm", "value": 150, "unit": "mm",
                    "verification_status": "VERIFIED_FROM_SOURCE", "provenance": source,
                },
                {
                    "name": "inverter_rated_input_current_a", "value": 40, "unit": "A",
                    "verification_status": "VERIFIED_FROM_SOURCE", "provenance": source,
                },
            ],
        },
        "battery_main_fuse": {
            **_component("dc_fuse", model="FastFuse-100A"),
            "attributes": [
                {
                    "name": "rated_current_a", "value": 100, "unit": "A",
                    "verification_status": "VERIFIED_FROM_SOURCE",
                    "provenance": {
                        "source_url": "https://example.com/fuse-datasheet.pdf",
                        "source_location": "Rated current, table 1",
                        "reviewed_by_engineering": True,
                    },
                },
                {
                    "name": "fuse_fast_acting", "value": True, "unit": "—",
                    "verification_status": "VERIFIED_FROM_SOURCE",
                    "provenance": {
                        "source_url": "https://example.com/fuse-datasheet.pdf",
                        "source_location": "Time-current curve, page 2",
                        "reviewed_by_engineering": True,
                    },
                },
            ],
        },
    }
    distance = {
        "value": 175, "unit": "mm", "verification_status": "VERIFIED_FROM_SOURCE",
        "provenance": {
            "source_url": "https://example.com/installation-inspection.pdf",
            "source_location": "Photo and measured fuse-to-battery distance, page 1",
            "reviewed_by_engineering": True,
        },
    }
    report = evaluate_system_engineering_readiness(
        selected_components=components,
        values={"battery_fuse_distance_from_battery_mm": distance},
    )
    assert _check(report, "PROT-BATTERY-FAST-FUSE")["status"] == "FAIL"


def test_ipower_neutral_to_pe_bond_is_prohibited_and_checked():
    manual = {
        "source_url": "https://www.epever.com/wp-content/uploads/2021/09/IPower-Plus-Manual-EN-V3.4.pdf",
        "source_location": "Wiring sequence, AC loads connection, printed p. 26",
        "reviewed_by_engineering": True,
    }
    inverter = {
        **_component("inverter", manufacturer="EPEVER", model="IP500-12-Plus"),
        "attributes": [{
            "name": "ac_output_neutral_ground_bond_allowed",
            "value": False,
            "unit": "—",
            "verification_status": "VERIFIED_FROM_SOURCE",
            "provenance": manual,
        }],
    }
    verified_installation = {
        "verification_status": "VERIFIED_FROM_SOURCE",
        "provenance": {
            "source_url": "https://example.com/ac-wiring-inspection.pdf",
            "source_location": "AC output wiring inspection, page 1",
            "reviewed_by_engineering": True,
        },
        "unit": "—",
    }
    no_bond = evaluate_system_engineering_readiness(
        selected_components={"inverter": inverter},
        values={"ac_neutral_ground_bond_present": {"value": 0, **verified_installation}},
    )
    bonded = evaluate_system_engineering_readiness(
        selected_components={"inverter": inverter},
        values={"ac_neutral_ground_bond_present": {"value": 1, **verified_installation}},
    )
    assert _check(no_bond, "INV-AC-NEUTRAL-GROUND-BOND")["status"] == "PASS"
    assert _check(bonded, "INV-AC-NEUTRAL-GROUND-BOND")["status"] == "FAIL"



def test_ipower_battery_fuse_rating_must_be_between_2_and_2_5_times_oem_input_current():
    source = {
        "source_url": "https://www.epever.com/wp-content/uploads/2021/09/IPower-Plus-Manual-EN-V3.4.pdf",
        "source_location": "Wiring sequence, battery connection, printed p. 26",
        "reviewed_by_engineering": True,
    }
    fuse_source = {
        "source_url": "https://example.com/fuse-datasheet.pdf",
        "source_location": "Rated current and time-current curve, page 2",
        "reviewed_by_engineering": True,
    }
    components = {
        "inverter": {
            **_component("inverter", manufacturer="EPEVER", model="IP500-12-Plus"),
            "attributes": [
                {
                    "name": "battery_fuse_fast_acting_required", "value": True, "unit": "—",
                    "verification_status": "VERIFIED_FROM_SOURCE", "provenance": source,
                },
                {
                    "name": "battery_fuse_max_distance_mm", "value": 150, "unit": "mm",
                    "verification_status": "VERIFIED_FROM_SOURCE", "provenance": source,
                },
                {
                    "name": "inverter_rated_input_current_a", "value": 60, "unit": "A",
                    "verification_status": "VERIFIED_FROM_SOURCE", "provenance": source,
                },
            ],
        },
        "battery_main_fuse": {
            **_component("dc_fuse", model="FastFuse-100A"),
            "attributes": [
                {
                    "name": "rated_current_a", "value": 100, "unit": "A",
                    "verification_status": "VERIFIED_FROM_SOURCE", "provenance": fuse_source,
                },
                {
                    "name": "fuse_fast_acting", "value": True, "unit": "—",
                    "verification_status": "VERIFIED_FROM_SOURCE", "provenance": fuse_source,
                },
            ],
        },
    }
    report = evaluate_system_engineering_readiness(
        selected_components=components,
        values={
            "battery_fuse_distance_from_battery_mm": {
                "value": 120, "unit": "mm", "verification_status": "VERIFIED_FROM_SOURCE",
                "provenance": {
                    "source_url": "https://example.com/installation-inspection.pdf",
                    "source_location": "Measured distance, page 1",
                    "reviewed_by_engineering": True,
                },
            }
        },
    )
    assert _check(report, "PROT-BATTERY-FAST-FUSE")["status"] == "FAIL"



@pytest.mark.parametrize("status", ["CONFLICT", "FAILED_VALIDATION"])
def test_conflicted_explicit_ac_demand_is_not_hidden_by_selected_load_sum(status):
    from energy_engine.selection.system_validation import _aggregate_ac_load_power

    components = {
        "lamp": {
            **_component("electrical_load", model="LAMP-100W"),
            "component_id": "LOAD-001",
            "attributes": [{"name": "rated_power_w", "value": 100, "unit": "W"}],
        }
    }
    report = _aggregate_ac_load_power(
        components,
        {
            "ac_load_power_w": {
                "value": None,
                "unit": "W",
                "verification_status": status,
                "provenance": {"conflict": "Two declared scenario demands differ."},
            }
        },
    )
    assert report["value"] is None
    assert report["verification_status"] == status
    assert report["source"] == "PROJECT_SCENARIO_INPUT"
