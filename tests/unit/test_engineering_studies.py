from __future__ import annotations

import pytest

from energy_engine.physics.conductors.ampacity import (
    AmpacityCalculationError,
    check_conductor_overload_coordination,
    corrected_ampacity,
    evaluate_conductor_candidate,
    rank_conductor_candidates,
)
from energy_engine.physics.protection.coordination import (
    ProtectionCalculationError,
    adiabatic_minimum_conductor_section,
    calculate_dc_fault_current,
    calculate_thevenin_fault_current,
    check_gpv_string_fuse,
    check_overcurrent_device,
    check_spd_voltage_coordination,
    check_time_current_selectivity,
    check_tn_fault_loop_disconnection,
    check_tt_earth_fault_protection,
)
from energy_engine.physics.storage.dispatch import (
    BatteryDispatchError,
    simulate_battery_dispatch,
    simulate_battery_pulse_2rc,
)
from energy_engine.physics.thermal.derating import (
    DeratingCalculationError,
    check_environmental_limits,
    interpolate_oem_derating_curve,
    interpolate_oem_derating_surface,
)
from energy_engine.physics.economics.lifecycle import (
    LifecycleEconomicsError,
    lifecycle_cost_analysis,
    validate_bom_quote,
)
from energy_engine.physics.loads.motor import (
    evaluate_motor_start_event,
    motor_rated_line_current_a,
)
from energy_engine.physics.compliance.matrix import evaluate_compliance_matrix
from energy_engine.selection.engineering_study_integration import attach_engineering_study_results


NORMATIVE_EVIDENCE = {
    "jurisdiction": "PE",
    "standard": "NTP-IEC / IEC",
    "edition": "Project-adopted edition",
    "clause_or_table": "Clause/table verified by reviewer",
    "document": "Controlled engineering copy",
    "page": "25",
    "source_url": "https://example.com/controlled-document",
    "reviewed_by_engineering": True,
    "reviewer_id": "ENG-001",
    "review_date": "2026-12-13",
}
DEVICE_EVIDENCE = {
    **NORMATIVE_EVIDENCE,
    "device_standard": "IEC 60947-2",
    "device_category": "Circuit-breaker",
    "device_model": "CB-001",
    "device_datasheet_revision": "A",
    "device_voltage_rating_reference": "Voltage ratings table",
    "breaking_capacity_rating_reference": "Icu table at 400 V AC",
    "minimum_fault_current_source": "Minimum loop current calculation",
    "maximum_fault_current_source": "Maximum fault current calculation",
    "fault_level_study_reference": "FAULT-STUDY-001",
}
CURVE_EVIDENCE = {
    "downstream_document": "Device A curve",
    "downstream_revision": "A",
    "upstream_document": "Device B curve",
    "upstream_revision": "B",
    "source_url": "https://example.com/curves",
    "page_or_curve_id": "TCC-01",
    "curve_tolerance_reference": "Manufacturer tolerance envelope",
    "settings_reference": "Actual device settings schedule",
    "tolerance_envelope_reviewed": True,
    "reviewed_by_engineering": True,
    "reviewer_id": "ENG-001",
    "review_date": "2026-12-13",
}
THERMAL_EVIDENCE = {
    "manufacturer": "OEM",
    "mpn": "MPN-001",
    "document": "Datasheet",
    "revision": "A",
    "page_or_curve_id": "Curve 4",
    "source_url": "https://example.com/datasheet",
    "reviewed_by_engineering": True,
    "reviewer_id": "ENG-001",
    "review_date": "2026-12-13",
}
ENVIRONMENT_EVIDENCE = {
    "manufacturer": "OEM",
    "mpn": "MPN-001",
    "document": "Manual",
    "revision": "A",
    "page_or_table": "Table 4",
    "source_url": "https://example.com/manual",
    "reviewed_by_engineering": True,
    "reviewer_id": "ENG-001",
    "review_date": "2026-12-13",
}
BESS_EVIDENCE = {
    "battery_mpn": "BAT-001",
    "battery_datasheet_revision": "A",
    "bms_limit_source": "BMS specification",
    "inverter_efficiency_source": "Inverter curve",
    "mppt_efficiency_source": "MPPT curve",
    "load_profile_source": "Measured load profile",
    "reviewed_by_engineering": True,
    "reviewer_id": "ENG-001",
    "review_date": "2026-12-13",
}
TCO_EVIDENCE = {
    "capex_source": "Supplier quotes",
    "opex_basis": "Annual operating cost study",
    "maintenance_basis": "O&M plan",
    "annual_energy_calculation_source": "Measured/simulated annual energy",
    "currency_fx_basis": "PEN nominal 2026",
    "cashflow_basis": "REAL",
    "base_year": "2026",
    "energy_boundary": "AC load bus",
    "price_basis": "PEN real 2026",
    "reviewed_by_finance_or_engineering": True,
    "reviewer_id": "FIN-001",
    "review_date": "2026-12-13",
}


def test_ampacity_and_overload_coordination_with_reviewed_source():
    ampacity = corrected_ampacity(
        24.0,
        {"temperature": 0.94, "grouping": 0.80},
        normative_evidence=NORMATIVE_EVIDENCE,
    )
    assert ampacity["corrected_ampacity_a"] == pytest.approx(18.048)
    assert ampacity["release_status"] == "PASS"

    coordination = check_conductor_overload_coordination(
        design_current_a=12,
        protective_device_rating_a=15,
        corrected_ampacity_a=18.048,
        conventional_operating_current_a=25,
        conventional_operating_factor=1.45,
        normative_evidence=NORMATIVE_EVIDENCE,
    )
    assert coordination["calculation_status"] == "PASS"
    assert coordination["release_status"] == "PASS"


def test_ampacity_rejects_missing_or_nonphysical_factors():
    with pytest.raises(AmpacityCalculationError):
        corrected_ampacity(24, {})
    with pytest.raises(AmpacityCalculationError):
        corrected_ampacity(24, {"grouping": 0})
    with pytest.raises(AmpacityCalculationError):
        corrected_ampacity(float("nan"), {"temperature": 0.9})


def test_conductor_candidate_requires_voltage_drop_short_circuit_and_evidence():
    result = evaluate_conductor_candidate(
        section_mm2=6,
        base_ampacity_a=24,
        correction_factors={"temperature": 0.94, "grouping": 0.9},
        design_current_a=12,
        protective_device_rating_a=15,
        conventional_operating_current_a=21.75,
        conventional_operating_factor=1.45,
        voltage_drop_pct=1.2,
        maximum_voltage_drop_pct=3.0,
        required_short_circuit_section_mm2=4.0,
        normative_evidence=NORMATIVE_EVIDENCE,
    )
    assert result["calculation_status"] == "PASS"
    assert result["release_status"] == "PASS"
    assert result["corrected_ampacity_a"] == pytest.approx(20.304)


def test_candidate_ranking_uses_only_supplied_standard_rows():
    result = rank_conductor_candidates(
        [{"section_mm2": 4, "base_ampacity_a": 18, "voltage_drop_pct": 2.0, "source": "Table row A"},
         {"section_mm2": 6, "base_ampacity_a": 24, "voltage_drop_pct": 1.2, "source": "Table row B"}],
        correction_factors={"ambient": 1.0},
        design_current_a=12,
        protective_device_rating_a=15,
        conventional_operating_current_a=21.75,
        conventional_operating_factor=1.45,
        maximum_voltage_drop_pct=3.0,
        required_short_circuit_section_mm2=3.0,
        normative_evidence=NORMATIVE_EVIDENCE,
    )
    assert result["status"] == "PASS"
    assert result["selected"]["section_mm2"] == 4
    assert "smallest supplied" in result["selection_policy"].lower()


def test_fault_current_and_adiabatic_section():
    ac = calculate_thevenin_fault_current(voltage_v=230, resistance_ohm=0.2, reactance_ohm=0.1)
    assert ac["prospective_fault_current_a"] == pytest.approx(1028.591)
    dc = calculate_dc_fault_current(
        source_voltage_v=12.8,
        battery_internal_resistance_ohm=0.01,
        conductor_loop_resistance_ohm=0.005,
        busbar_and_contact_resistance_ohm=0.005,
    )
    assert dc["prospective_fault_current_a"] == pytest.approx(640)
    adiabatic = adiabatic_minimum_conductor_section(
        fault_current_a=500, clearing_time_s=0.1, thermal_k_a_sqrt_s_per_mm2=115
    )
    assert adiabatic["required_section_mm2"] == pytest.approx(1.374904, rel=1e-5)


def test_overcurrent_device_checks_overload_and_interrupting_capacity():
    report = check_overcurrent_device(
        design_current_a=12,
        device_rated_current_a=16,
        conductor_corrected_ampacity_a=20,
        prospective_fault_current_a=4000,
        device_breaking_capacity_a=6000,
        device_rated_voltage_v=400,
        system_nominal_voltage_v=230,
        device_current_type="AC",
        system_current_type="AC",
        minimum_fault_current_a=500,
        device_operating_current_a=100,
        maximum_disconnection_time_s=0.4,
        device_time_at_minimum_fault_current_s=0.15,
        conventional_operating_current_a=23,
        conventional_operating_factor=1.45,
        normative_evidence=DEVICE_EVIDENCE,
    )
    assert report["calculation_status"] == "PASS"
    assert report["release_status"] == "PASS"
    failed = check_overcurrent_device(
        design_current_a=12,
        device_rated_current_a=25,
        conductor_corrected_ampacity_a=20,
        prospective_fault_current_a=7000,
        device_breaking_capacity_a=6000,
        device_rated_voltage_v=400,
        system_nominal_voltage_v=230,
        device_current_type="AC",
        system_current_type="AC",
        minimum_fault_current_a=80,
        device_operating_current_a=100,
        maximum_disconnection_time_s=0.4,
        device_time_at_minimum_fault_current_s=0.5,
        conventional_operating_current_a=36,
        conventional_operating_factor=1.45,
        normative_evidence=DEVICE_EVIDENCE,
    )
    assert failed["calculation_status"] == "FAIL"


def test_gpv_fuse_application_screen_and_evidence():
    report = check_gpv_string_fuse(
        fuse_category="gPV",
        fuse_rated_current_a=15,
        module_maximum_series_fuse_a=15,
        string_design_current_a=12,
        string_cold_voc_v=48,
        fuse_rated_voltage_dc_v=100,
        maximum_reverse_fault_current_a=25,
        fuse_breaking_capacity_dc_a=10000,
        normative_evidence=NORMATIVE_EVIDENCE,
    )
    assert report["calculation_status"] == "PASS"
    assert report["release_status"] == "PASS"
    assert "time-current" in report["warning"].lower()


def test_time_current_selectivity_interpolates_only_inside_oem_curves():
    report = check_time_current_selectivity(
        downstream_curve=[{"current_a": 10, "time_s": 10, "time_min_s": 9, "time_max_s": 11}, {"current_a": 100, "time_s": 0.1, "time_min_s": 0.09, "time_max_s": 0.11}],
        upstream_curve=[{"current_a": 10, "time_s": 30, "time_min_s": 28, "time_max_s": 32}, {"current_a": 100, "time_s": 1, "time_min_s": 0.9, "time_max_s": 1.1}],
        fault_current_range_a=(10, 100),
        minimum_time_separation_s=0.2,
        curve_evidence=CURVE_EVIDENCE,
    )
    assert report["calculation_status"] == "PASS"
    assert report["release_status"] == "PASS"
    with pytest.raises(ProtectionCalculationError):
        check_time_current_selectivity(
            downstream_curve=[{"current_a": 10, "time_s": 10, "time_min_s": 9, "time_max_s": 11}, {"current_a": 10, "time_s": 1}],
            upstream_curve=[{"current_a": 10, "time_s": 30, "time_min_s": 28, "time_max_s": 32}, {"current_a": 100, "time_s": 2}],
            fault_current_range_a=(10, 100),
            minimum_time_separation_s=0.2,
        )


def test_tt_and_tn_fault_protection_keep_numeric_and_release_status_separate():
    tt = check_tt_earth_fault_protection(
        earth_electrode_resistance_ohm=20,
        residual_device_trip_current_a=0.03,
        allowable_touch_voltage_v=25,
        measured_trip_time_s=0.03,
        maximum_disconnection_time_s=0.2,
        normative_evidence={
            **NORMATIVE_EVIDENCE,
            "electrode_measurement_method": "Fall-of-potential",
            "electrode_measurement_report": "RA-TEST-01",
            "residual_device_model": "RCD-01",
            "residual_device_test_report": "RCD-TEST-01",
            "protective_conductor_continuity_report": "PE-TEST-01",
            "equipotential_bonding_report": "BOND-TEST-01",
        },
    )
    assert tt["calculation_status"] == "PASS"
    assert tt["release_status"] == "PASS"

    tn = check_tn_fault_loop_disconnection(
        nominal_phase_to_earth_voltage_v=230,
        measured_fault_loop_impedance_ohm=0.8,
        protective_device_operating_current_a=100,
        maximum_disconnection_time_s=0.4,
        device_time_at_fault_current_s=0.1,
        normative_evidence={
            **NORMATIVE_EVIDENCE,
            "loop_impedance_test_report": "TEST-01",
            "device_model": "MCB-01",
            "device_curve_reference": "Curve C",
            "protective_conductor_continuity_report": "PE-TEST-02",
            "equipotential_bonding_report": "BOND-TEST-02",
        },
    )
    assert tn["calculation_status"] == "PASS"
    assert tn["release_status"] == "PASS"


def test_spd_coordination_checks_uc_and_effective_up():
    report = check_spd_voltage_coordination(
        maximum_continuous_system_voltage_v=100,
        spd_maximum_continuous_operating_voltage_v=120,
        spd_protection_level_up_v=1.5,
        equipment_impulse_withstand_voltage_uw_v=2.5,
        connection_lead_voltage_rise_v=0.2,
        normative_evidence={
            **NORMATIVE_EVIDENCE,
            "spd_type": "Type 2 PV DC",
            "system_earthing": "TN-S",
            "risk_assessment_reference": "RA-001",
            "backup_protection_reference": "BACKUP-001",
            "installation_location": "PV DC combiner",
            "upstream_overcurrent_device_reference": "OCPD-001",
        },
    )
    assert report["calculation_status"] == "PASS"
    assert report["release_status"] == "PASS"
    assert report["effective_protection_level_up_v"] == pytest.approx(1.7)


def test_battery_dispatch_energy_soc_and_curtailed_pv():
    report = simulate_battery_dispatch(
        profile=[{"duration_h": 1, "pv_dc_power_w": 0, "load_ac_power_w": 100}],
        nominal_energy_kwh=1,
        initial_soc_pct=90,
        minimum_soc_pct=20,
        maximum_soc_pct=100,
        inverter_efficiency_pct=100,
        mppt_efficiency_pct=100,
        battery_charge_efficiency_pct=100,
        battery_discharge_efficiency_pct=100,
        battery_voltage_min_v=10,
        maximum_charge_current_a=20,
        maximum_discharge_current_a=20,
        engineering_evidence=BESS_EVIDENCE,
    )
    assert report["calculation_status"] == "PASS"
    assert report["release_status"] == "PASS"
    assert report["final_soc_pct"] == pytest.approx(80)
    assert report["unmet_load_energy_kwh"] == pytest.approx(0)

    curtailed = simulate_battery_dispatch(
        profile=[{"duration_h": 1, "pv_dc_power_w": 1000, "load_ac_power_w": 0}],
        nominal_energy_kwh=1,
        initial_soc_pct=50,
        minimum_soc_pct=20,
        maximum_soc_pct=100,
        inverter_efficiency_pct=100,
        mppt_efficiency_pct=100,
        battery_charge_efficiency_pct=100,
        battery_discharge_efficiency_pct=100,
        battery_voltage_min_v=10,
        maximum_charge_current_a=10,
        maximum_discharge_current_a=20,
        engineering_evidence=BESS_EVIDENCE,
    )
    assert curtailed["calculation_status"] == "WARNING"
    assert curtailed["curtailed_energy_kwh"] == pytest.approx(0.9)


def test_battery_dispatch_fails_when_unmet_load_occurs():
    report = simulate_battery_dispatch(
        profile=[{"duration_h": 1, "pv_dc_power_w": 0, "load_ac_power_w": 500}],
        nominal_energy_kwh=1,
        initial_soc_pct=30,
        minimum_soc_pct=20,
        maximum_soc_pct=100,
        inverter_efficiency_pct=100,
        mppt_efficiency_pct=100,
        battery_charge_efficiency_pct=100,
        battery_discharge_efficiency_pct=100,
        battery_voltage_min_v=10,
        maximum_charge_current_a=10,
        maximum_discharge_current_a=10,
        engineering_evidence=BESS_EVIDENCE,
    )
    assert report["calculation_status"] == "FAIL"
    assert report["unmet_load_energy_kwh"] > 0


def test_battery_dispatch_rejects_invalid_soc_order():
    with pytest.raises(BatteryDispatchError):
        simulate_battery_dispatch(
            profile=[{"duration_h": 1, "pv_dc_power_w": 0, "load_ac_power_w": 10}],
            nominal_energy_kwh=1, initial_soc_pct=50, minimum_soc_pct=80,
            maximum_soc_pct=20, inverter_efficiency_pct=90, mppt_efficiency_pct=90,
            battery_charge_efficiency_pct=90, battery_discharge_efficiency_pct=90,
            battery_voltage_min_v=10, maximum_charge_current_a=10, maximum_discharge_current_a=10,
        )


def test_battery_2rc_pulse_reports_dynamic_voltage_and_never_releases_without_validation():
    report = simulate_battery_pulse_2rc(
        open_circuit_voltage_v=12.8,
        minimum_terminal_voltage_v=10.8,
        ohmic_resistance_ohm=0.02,
        branch_1_resistance_ohm=0.01,
        branch_1_capacitance_f=1000,
        branch_2_resistance_ohm=0.02,
        branch_2_capacitance_f=5000,
        current_profile=[{"duration_s": 1, "current_a": 30}],
    )
    assert report["calculation_status"] == "PASS"
    assert report["release_status"] == "HOLD"
    assert report["minimum_terminal_voltage_v"] < 12.8


def test_oem_derating_interpolation_and_no_extrapolation():
    report = interpolate_oem_derating_curve(
        operating_value=37.5,
        curve_points=[
            {"ambient_temperature_c": 25, "available_output_factor": 1.0},
            {"ambient_temperature_c": 50, "available_output_factor": 0.8},
        ],
        axis_name="ambient_temperature_c",
        curve_evidence=THERMAL_EVIDENCE,
    )
    assert report["available_output_factor"] == pytest.approx(0.9)
    assert report["release_status"] == "PASS"
    outside = interpolate_oem_derating_curve(
        operating_value=60,
        curve_points=[
            {"ambient_temperature_c": 25, "available_output_factor": 1.0},
            {"ambient_temperature_c": 50, "available_output_factor": 0.8},
        ],
        axis_name="ambient_temperature_c",
        curve_evidence=THERMAL_EVIDENCE,
    )
    assert outside["release_status"] == "HOLD"
    assert outside["available_output_factor"] is None


def test_oem_derating_surface_requires_complete_grid_and_interpolates_bilinear():
    report = interpolate_oem_derating_surface(
        operating_value_x=37.5,
        operating_value_y=1500,
        axis_x_name="ambient_temperature_c",
        axis_y_name="altitude_m",
        surface_points=[
            {"ambient_temperature_c": 25, "altitude_m": 0, "available_output_factor": 1.0},
            {"ambient_temperature_c": 50, "altitude_m": 0, "available_output_factor": 0.9},
            {"ambient_temperature_c": 25, "altitude_m": 3000, "available_output_factor": 0.9},
            {"ambient_temperature_c": 50, "altitude_m": 3000, "available_output_factor": 0.8},
        ],
        surface_evidence=THERMAL_EVIDENCE,
    )
    assert report["available_output_factor"] == pytest.approx(0.9)
    assert report["release_status"] == "PASS"
    with pytest.raises(DeratingCalculationError):
        interpolate_oem_derating_surface(
            operating_value_x=37.5,
            operating_value_y=1500,
            axis_x_name="ambient_temperature_c",
            axis_y_name="altitude_m",
            surface_points=[
                {"ambient_temperature_c": 25, "altitude_m": 0, "available_output_factor": 1.0},
                {"ambient_temperature_c": 50, "altitude_m": 0, "available_output_factor": 0.9},
                {"ambient_temperature_c": 25, "altitude_m": 3000, "available_output_factor": 0.9},
            ],
        )


def test_environmental_limits_require_minimum_maximum_and_review():
    result = check_environmental_limits(
        ambient_temperature_c=30,
        minimum_ambient_temperature_c=-5,
        maximum_ambient_temperature_c=45,
        site_altitude_m=2500,
        maximum_site_altitude_m=4000,
        relative_humidity_pct=60,
        maximum_relative_humidity_pct=95,
        evidence=ENVIRONMENT_EVIDENCE,
    )
    assert result["calculation_status"] == "PASS"
    assert result["release_status"] == "PASS"
    outside = check_environmental_limits(
        ambient_temperature_c=50,
        minimum_ambient_temperature_c=-5,
        maximum_ambient_temperature_c=45,
        site_altitude_m=2500,
        maximum_site_altitude_m=4000,
        relative_humidity_pct=60,
        maximum_relative_humidity_pct=95,
        evidence=ENVIRONMENT_EVIDENCE,
    )
    assert outside["calculation_status"] == "FAIL"


def test_lifecycle_cost_tco_and_lcoe_exact_cashflow():
    report = lifecycle_cost_analysis(
        initial_capex_pen=10000,
        annual_opex_pen=[100, 100],
        annual_maintenance_pen=[50, 50],
        annual_energy_delivered_kwh=[1000, 1000],
        discount_rate_pct=0,
        replacement_events=[{"year": 2, "cost_pen": 1000}],
        residual_value_pen=0,
        cashflow_basis="REAL",
        scenario_id="PUNO-OFFGRID-01",
        evidence=TCO_EVIDENCE,
    )
    assert report["net_present_cost_pen"] == pytest.approx(11300)
    assert report["lcoe_pen_per_kwh"] == pytest.approx(5.65)
    assert report["release_status"] == "PASS"


def test_quote_validation_converts_fx_and_computes_landed_cost():
    report = validate_bom_quote(
        manufacturer="OEM",
        mpn="MPN-001",
        supplier="Supplier Peru",
        quantity=2,
        unit_price=100,
        currency="PEN",
        quote_date="2026-12-01",
        valid_until="2026-12-31",
        delivery_country="PE",
        stock_status="IN_STOCK",
        lead_time_days=10,
        as_of_date="2026-12-13",
        offer_reference="Q-001",
        source_url="https://example.com/quote",
        incoterm="DAP",
        incoterm_location="Puno, Peru",
        freight_included=False,
        freight_cost_pen=20,
        taxes_included=False,
        import_taxes_pen=10,
        warranty_months=24,
        evidence_reviewed=True,
    )
    assert report["status"] == "PASS"
    assert report["landed_total_pen"] == pytest.approx(230)


def test_quote_validation_rejects_undocumented_foreign_currency():
    with pytest.raises(LifecycleEconomicsError):
        validate_bom_quote(
            manufacturer="OEM", mpn="MPN-001", supplier="Supplier", quantity=1,
            unit_price=100, currency="USD", quote_date="2026-12-01", valid_until="2026-12-31",
            delivery_country="PE", stock_status="IN_STOCK", lead_time_days=10,
            as_of_date="2026-12-13", offer_reference="Q-001", source_url="https://example.com",
            incoterm="DAP", incoterm_location="Lima", freight_included=True, freight_cost_pen=None,
            taxes_included=True, import_taxes_pen=None, warranty_months=24, evidence_reviewed=True,
        )


def test_motor_current_and_transient_event_require_measured_or_oem_data():
    rated = motor_rated_line_current_a(
        mechanical_output_power_w=750,
        efficiency_pct=90,
        power_factor=0.8,
        line_voltage_v=230,
        phase_count=1,
    )
    assert rated["rated_line_current_a"] == pytest.approx(4.528985507, rel=1e-7)
    start = evaluate_motor_start_event(
        measured_or_oem_starting_current_a=40,
        starting_duration_s=1.2,
        supply_voltage_v=230,
        phase_count=1,
        inverter_surge_current_limit_a=50,
        inverter_surge_apparent_power_limit_va=10000,
        inverter_surge_duration_limit_s=5,
        motor_start_power_factor=0.55,
        evidence={
            "motor_document": "Motor curve", "motor_revision": "A",
            "starter_document": "DOL starter", "inverter_document": "IP500 manual",
            "inverter_revision": "V3.4", "source_url": "https://example.com",
            "reviewed_by_engineering": True, "reviewer_id": "ENG-001", "review_date": "2026-12-13",
        },
    )
    assert start["calculation_status"] == "PASS"
    assert start["release_status"] == "PASS"
    missing = evaluate_motor_start_event(
        measured_or_oem_starting_current_a=None, starting_duration_s=None, supply_voltage_v=230,
        phase_count=1, inverter_surge_current_limit_a=None, inverter_surge_apparent_power_limit_va=None,
        inverter_surge_duration_limit_s=None,
        motor_start_power_factor=None,
    )
    assert missing["release_status"] == "HOLD"


def test_compliance_matrix_cannot_pass_empty_or_missing_required_standard():
    empty = evaluate_compliance_matrix(rows=[], jurisdiction="PE")
    assert empty["overall_status"] == "HOLD"
    report = evaluate_compliance_matrix(
        rows=[{
            "requirement_id": "PE-712-001",
            "standard_id": "NTP-IEC-60364-7-712-2025",
            "standard_edition": "2025",
            "clause": "712.xx",
            "requirement": "Requirement defined by the responsible engineer",
            "applicability": "APPLICABLE",
            "outcome": "COMPLIANT",
            "evidence_reference": "CALC-001",
            "page_or_location": "Drawing E-01, page 4",
            "verification_method": "Inspection and calculation",
            "reviewer_id": "ENG-001",
            "review_date": "2026-12-13",
            "reviewed_by_engineering": True,
        }],
        jurisdiction="PE",
        required_standard_ids=["NTP-IEC-60364-7-712-2025", "CNE-UTILIZACION"],
    )
    assert report["overall_status"] == "HOLD"
    assert any(item["standard_id"] == "CNE-UTILIZACION" and item["status"] == "HOLD" for item in report["requirements"])


def test_compliance_not_applicable_requires_reason_and_review():
    result = evaluate_compliance_matrix(
        rows=[{
            "requirement_id": "PE-REQ-001",
            "standard_id": "CNE-UTILIZACION",
            "standard_edition": "Current project edition",
            "clause": "Section 010",
            "requirement": "Requirement not applicable to this system boundary",
            "applicability": "NOT_APPLICABLE",
            "outcome": "NOT_ASSESSED",
            "not_applicable_reason": "Project is isolated and outside the stated clause scope, subject to authority confirmation",
            "reviewer_id": "ENG-001",
            "review_date": "2026-12-13",
            "reviewed_by_engineering": True,
        }],
        jurisdiction="PE",
    )
    assert result["overall_status"] == "WARNING"
    assert result["release_allowed"] is False


def test_study_integration_keeps_partial_circuit_scope_on_hold():
    readiness = {"checks": []}
    components = {
        "pv": {"component_type_id": "pv_module", "model": "PV-001"},
        "inv": {"component_type_id": "inverter", "model": "INV-001"},
    }
    report = attach_engineering_study_results(
        readiness,
        {
            "conductor_protection": {
                "release_status": "PASS",
                "declared_total_circuits": 3,
                "registered_circuits": 1,
                "scope_complete": True,
                "circuits": {"PV-DC-01": {"release_status": "PASS", "circuit_domain": "PV-DC"}},
            }
        },
        components,
    )
    cable = next(item for item in report["checks"] if item["check_id"] == "CABLE-AMPACITY-DROP-FAULT")
    assert cable["status"] == "HOLD"
    assert report["release_allowed"] is False



def test_engineering_studies_streamlit_page_imports():
    from apps.web.views.engineering_studies import render_engineering_studies_page

    assert callable(render_engineering_studies_page)


def test_overload_coordination_never_skips_missing_conventional_operating_data():
    report = check_conductor_overload_coordination(
        design_current_a=12,
        protective_device_rating_a=15,
        corrected_ampacity_a=20,
        normative_evidence=NORMATIVE_EVIDENCE,
    )
    assert report["calculation_status"] == "HOLD"
    assert "conventional_operating_current_a" in report["missing"]
    assert "conventional_operating_factor" in report["missing"]


def test_engineering_study_catalog_models_have_unique_ids_and_registered_attributes():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    catalog = json.loads(
        (root / "data" / "catalogs" / "engineering_study_catalog.json").read_text(encoding="utf-8")
    )
    attributes = json.loads(
        (root / "data" / "catalogs" / "attribute_catalog.json").read_text(encoding="utf-8")
    )["attributes"]
    models = catalog["models"]
    model_ids = [item["id"] for item in models]
    attribute_ids = {item["id"] for item in attributes}
    assert len(model_ids) == len(set(model_ids))
    referenced = {
        variable_id
        for model in models
        for variable_id in (*model["inputs"], model["output"])
    }
    assert referenced <= attribute_ids
