from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from energy_engine.catalog.registry import get_formulas
from energy_engine.selection.material_sequence import build_material_sequence_matrix

from energy_engine.physics.conductors.ampacity import (
    check_conductor_overload_coordination, evaluate_conductor_candidate,
    rank_conductor_candidates,
)
from energy_engine.physics.conductors.voltage_drop import (
    calculate_ac_voltage_change, calculate_dc_voltage_drop,
)
from energy_engine.physics.economics.lifecycle import lifecycle_cost_analysis, validate_bom_quote
from energy_engine.physics.protection.coordination import (
    adiabatic_minimum_conductor_section, calculate_dc_fault_current,
    calculate_thevenin_fault_current, check_gpv_string_fuse, check_overcurrent_device,
    check_spd_voltage_coordination, check_time_current_selectivity,
    check_tn_fault_loop_disconnection, check_tt_earth_fault_protection,
)
from energy_engine.physics.storage.dispatch import simulate_battery_dispatch, simulate_battery_pulse_2rc
from energy_engine.physics.thermal.derating import (
    check_environmental_limits, interpolate_oem_derating_curve, interpolate_oem_derating_surface,
)
from energy_engine.physics.loads.motor import evaluate_motor_start_event, motor_rated_line_current_a
from energy_engine.physics.compliance.matrix import evaluate_compliance_matrix

_STATUS_ORDER = {"PASS": 0, "WARNING": 1, "HOLD": 2, "FAIL": 3}


def _parse_object(raw: str, label: str) -> dict[str, Any]:
    try:
        result = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label}: JSON inválido ({exc.msg}).") from exc
    if not isinstance(result, dict):
        raise ValueError(f"{label}: se requiere un objeto JSON.")
    return result


def _parse_list(raw: str, label: str) -> list[dict[str, Any]]:
    try:
        result = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label}: JSON inválido ({exc.msg}).") from exc
    if not isinstance(result, list) or not all(isinstance(item, dict) for item in result):
        raise ValueError(f"{label}: se requiere una lista de objetos JSON.")
    return result


def _overall(*statuses: str) -> str:
    valid = [str(item).upper() for item in statuses if str(item).upper() in _STATUS_ORDER]
    return max(valid, key=lambda item: _STATUS_ORDER[item]) if valid else "HOLD"


def _show_result(result: dict[str, Any]) -> None:
    st.markdown(f"**Estado de cálculo:** {result.get('calculation_status', result.get('status', 'HOLD'))}")
    st.markdown(f"**Estado de liberación:** {result.get('release_status', result.get('status', 'HOLD'))}")
    if result.get("missing"):
        st.warning("Datos pendientes: " + ", ".join(map(str, result["missing"])))
    if result.get("missing_evidence"):
        st.warning("Evidencia pendiente: " + ", ".join(map(str, result["missing_evidence"])))
    if result.get("reason") or result.get("warning") or result.get("release_reason"):
        st.info(str(result.get("reason") or result.get("warning") or result.get("release_reason")))
    if result.get("checks"):
        st.dataframe(pd.DataFrame(result["checks"]), width="stretch", hide_index=True)
    with st.expander("Datos completos del estudio", expanded=False):
        st.json(result)


def render_engineering_studies_page() -> None:
    """Engineering study workspace with explicit inputs and auditable release states."""
    st.title("Estudios técnicos y liberación de ingeniería")
    st.caption(
        "Cálculos por circuito/equipo, evidencia trazable y estados conservadores. "
        "No se codifican tablas de ampacidad, k adiabático, multiplicadores de arranque, límites SPD ni curvas OEM por defecto."
    )
    project = st.session_state.setdefault("ese_project", {})
    studies = project.setdefault("engineering_studies", {})
    if not project.get("country"):
        project["country"] = "PE"

    summary = [
        {"Estudio": label, "Estado": (studies.get(key) or {}).get("release_status", (studies.get(key) or {}).get("overall_status", "HOLD"))}
        for key, label in (
            ("conductor_protection", "Conductores y protección"),
            ("battery_dispatch", "Despacho temporal BESS"),
            ("earth_fault_protection", "Puesta a tierra"),
            ("thermal_derating", "Derating OEM"),
            ("lifecycle_economics", "TCO / LCOE"),
            ("compliance_matrix", "Matriz normativa"),
        )
    ]
    st.dataframe(pd.DataFrame(summary), width="stretch", hide_index=True)
    st.warning(
        "PASS de un cálculo no certifica el sistema. Para liberar se requieren alcance completo, "
        "MPN/revisión exactos, fuentes controladas, revisión competente, planos y ensayos de puesta en servicio."
    )

    tabs = st.tabs([
        "Conductores y protecciones", "BESS y motores", "Tierra y SPD",
        "Térmico OEM", "BOM y economía", "Normativa y cumplimiento",
        "Secuencia eléctrica y materiales", "Experimento & datos AI/ML",
    ])

    with tabs[0]:
        st.subheader("Memoria por circuito")
        st.caption("Un objeto por circuito del unifilar. Registra todos los circuitos de la frontera y declara el total real.")
        with st.form("ese-engineering-conductor-form"):
            declared_count = st.number_input("Número total de circuitos del alcance", min_value=1, max_value=5000, value=1, step=1)
            complete = st.checkbox("Confirmo que el registro cubre todos los circuitos incluidos en el unifilar y anexos")
            raw = st.text_area(
                "Circuitos JSON",
                height=300,
                placeholder='[\n {"circuit_id":"PV-DC-01","circuit_domain":"PV-DC","base_ampacity_a":24,"correction_factors":{"temperature":0.94,"grouping":0.8},"design_current_a":12,"protective_device_rating_a":15,"conventional_operating_current_a":18,"conventional_operating_factor":1.45,"section_mm2":4,"maximum_voltage_drop_pct":2,"voltage_drop_inputs":{"kind":"DC","resistivity_ohm_m_at_reference":0.0000000172,"temperature_coefficient_per_k":0.00393,"reference_temperature_c":20,"operating_temperature_c":50,"length_one_way_m":15,"cross_section_mm2":4,"current_a":12,"parallel_runs_per_pole":1,"nominal_voltage_v":48},"fault_model":{"type":"DC_RESISTIVE_LOOP","source_voltage_v":48,"battery_internal_resistance_ohm":0.02,"conductor_loop_resistance_ohm":0.01,"busbar_and_contact_resistance_ohm":0.005},"clearing_time_s":0.1,"thermal_k_a_sqrt_s_per_mm2":115,"device_breaking_capacity_a":6000,"device_rated_voltage_v":100,"system_nominal_voltage_v":48,"device_current_type":"DC","system_current_type":"DC","minimum_fault_model":{"type":"DC_RESISTIVE_LOOP","source_voltage_v":48,"battery_internal_resistance_ohm":0.02,"conductor_loop_resistance_ohm":0.2,"busbar_and_contact_resistance_ohm":0.005},"minimum_fault_current_a":213.33333333333334,"device_operating_current_a":50,"maximum_disconnection_time_s":0.4,"device_time_at_minimum_fault_current_s":0.15,"candidate_sections":[{"section_mm2":4,"base_ampacity_a":24,"source":"Fila exacta de tabla aportada"},{"section_mm2":6,"base_ampacity_a":32,"source":"Fila exacta de tabla aportada"}],"normative_evidence":{"jurisdiction":"PE","standard":"Norma adoptada","edition":"Edición aplicable","clause_or_table":"Cláusula/tabla exacta","document":"Documento controlado","page":"Página","source_url":"URL","device_standard":"IEC 60947-2 or applicable DC device standard","device_category":"fuse/MCB/MCCB exact category","device_model":"MPN exact","device_datasheet_revision":"Revision","device_voltage_rating_reference":"Table/page","breaking_capacity_rating_reference":"Icu/Icn at actual voltage","minimum_fault_current_source":"Minimum loop calculation","maximum_fault_current_source":"Maximum source calculation","fault_level_study_reference":"Fault study ID","reviewed_by_engineering":false,"reviewer_id":"ID","review_date":"AAAA-MM-DD"}}\n]',
                help="Estructura ilustrativa, no valores de diseño. Sustituye con datos reales de placa, instalación y edición aplicable.",
            )
            submitted = st.form_submit_button("Calcular memoria por circuito", type="primary")
        if submitted:
            try:
                rows = _parse_list(raw, "Circuitos")
                circuit_results: dict[str, dict[str, Any]] = {}
                for row in rows:
                    cid = str(row.get("circuit_id") or "").strip()
                    if not cid or cid in circuit_results:
                        raise ValueError("Cada circuito necesita un circuit_id único y no vacío.")
                    evidence = row.get("normative_evidence") or {}
                    factors = row.get("correction_factors") or {}
                    ampacity = corrected_ampacity(row["base_ampacity_a"], factors, normative_evidence=evidence)
                    overload = check_conductor_overload_coordination(
                        design_current_a=row["design_current_a"],
                        protective_device_rating_a=row["protective_device_rating_a"],
                        corrected_ampacity_a=ampacity["corrected_ampacity_a"],
                        conventional_operating_current_a=row.get("conventional_operating_current_a"),
                        conventional_operating_factor=row.get("conventional_operating_factor"),
                        normative_evidence=evidence,
                    )

                    fault_model = row.get("fault_model")
                    if fault_model:
                        model = dict(fault_model)
                        model_type = str(model.pop("type", "")).upper()
                        if model_type == "AC_THEVENIN":
                            fault_result = calculate_thevenin_fault_current(**model)
                        elif model_type == "DC_RESISTIVE_LOOP":
                            fault_result = calculate_dc_fault_current(**model)
                        else:
                            raise ValueError(f"{cid}: fault_model.type debe ser AC_THEVENIN o DC_RESISTIVE_LOOP")
                        fault_current = fault_result["prospective_fault_current_a"]
                        if row.get("fault_current_a") is not None and not math.isclose(
                            float(row["fault_current_a"]), fault_current, rel_tol=1e-6, abs_tol=1e-9
                        ):
                            raise ValueError(f"{cid}: fault_current_a declarado discrepa del modelo de falla calculado")
                    else:
                        fault_result = None
                        fault_current = row["fault_current_a"]

                    minimum_fault_model = row.get("minimum_fault_model")
                    if minimum_fault_model:
                        minimum_model = dict(minimum_fault_model)
                        minimum_model_type = str(minimum_model.pop("type", "")).upper()
                        if minimum_model_type == "AC_THEVENIN":
                            minimum_fault_result = calculate_thevenin_fault_current(**minimum_model)
                        elif minimum_model_type == "DC_RESISTIVE_LOOP":
                            minimum_fault_result = calculate_dc_fault_current(**minimum_model)
                        else:
                            raise ValueError(
                                f"{cid}: minimum_fault_model.type debe ser AC_THEVENIN o DC_RESISTIVE_LOOP"
                            )
                        minimum_fault_current = minimum_fault_result["prospective_fault_current_a"]
                        if row.get("minimum_fault_current_a") is not None and not math.isclose(
                            float(row["minimum_fault_current_a"]), minimum_fault_current,
                            rel_tol=1e-6, abs_tol=1e-9
                        ):
                            raise ValueError(f"{cid}: minimum_fault_current_a discrepa del modelo mínimo calculado")
                    else:
                        minimum_fault_result = None
                        minimum_fault_current = row["minimum_fault_current_a"]

                    adiabatic = adiabatic_minimum_conductor_section(
                        fault_current_a=fault_current,
                        clearing_time_s=row["clearing_time_s"],
                        thermal_k_a_sqrt_s_per_mm2=row["thermal_k_a_sqrt_s_per_mm2"],
                    )
                    protection = check_overcurrent_device(
                        design_current_a=row["design_current_a"],
                        device_rated_current_a=row["protective_device_rating_a"],
                        conductor_corrected_ampacity_a=ampacity["corrected_ampacity_a"],
                        prospective_fault_current_a=fault_current,
                        device_breaking_capacity_a=row["device_breaking_capacity_a"],
                        device_rated_voltage_v=row["device_rated_voltage_v"],
                        system_nominal_voltage_v=row["system_nominal_voltage_v"],
                        device_current_type=row["device_current_type"],
                        system_current_type=row["system_current_type"],
                        minimum_fault_current_a=minimum_fault_current,
                        device_operating_current_a=row["device_operating_current_a"],
                        maximum_disconnection_time_s=row["maximum_disconnection_time_s"],
                        device_time_at_minimum_fault_current_s=row["device_time_at_minimum_fault_current_s"],
                        conventional_operating_current_a=row.get("conventional_operating_current_a"),
                        conventional_operating_factor=row.get("conventional_operating_factor"),
                        normative_evidence=evidence,
                    )

                    voltage_drop_inputs = row.get("voltage_drop_inputs")
                    if voltage_drop_inputs:
                        drop_data = dict(voltage_drop_inputs)
                        drop_kind = str(drop_data.pop("kind", "")).upper()
                        if drop_kind == "DC":
                            voltage_drop_result = calculate_dc_voltage_drop(**drop_data)
                        elif drop_kind in {"AC_SINGLE_PHASE", "AC_THREE_PHASE_BALANCED"}:
                            drop_data["system"] = (
                                "SINGLE_PHASE" if drop_kind == "AC_SINGLE_PHASE" else "THREE_PHASE_BALANCED"
                            )
                            voltage_drop_result = calculate_ac_voltage_change(**drop_data)
                        else:
                            raise ValueError(
                                f"{cid}: voltage_drop_inputs.kind debe ser DC, AC_SINGLE_PHASE o AC_THREE_PHASE_BALANCED"
                            )
                        voltage_drop_pct = voltage_drop_result["voltage_change_pct"]
                        if row.get("voltage_drop_pct") is not None and not math.isclose(
                            float(row["voltage_drop_pct"]), voltage_drop_pct, rel_tol=1e-6, abs_tol=1e-6
                        ):
                            raise ValueError(f"{cid}: voltage_drop_pct declarado discrepa del cálculo de conductor")
                    else:
                        voltage_drop_result = None
                        voltage_drop_pct = row.get("voltage_drop_pct")

                    candidate = evaluate_conductor_candidate(
                        section_mm2=row["section_mm2"], base_ampacity_a=row["base_ampacity_a"],
                        correction_factors=factors, design_current_a=row["design_current_a"],
                        protective_device_rating_a=row["protective_device_rating_a"],
                        conventional_operating_current_a=row.get("conventional_operating_current_a"),
                        conventional_operating_factor=row.get("conventional_operating_factor"),
                        voltage_drop_pct=voltage_drop_pct,
                        maximum_voltage_drop_pct=row.get("maximum_voltage_drop_pct"),
                        required_short_circuit_section_mm2=adiabatic["required_section_mm2"],
                        normative_evidence=evidence,
                    )
                    ranking = None
                    candidate_rows = row.get("candidate_sections") or []
                    if candidate_rows:
                        evaluated_rows = []
                        for candidate_row in candidate_rows:
                            item = dict(candidate_row)
                            if voltage_drop_inputs:
                                drop_data = dict(voltage_drop_inputs)
                                drop_kind = str(drop_data.pop("kind", "")).upper()
                                drop_data["cross_section_mm2"] = item["section_mm2"]
                                if drop_kind == "DC":
                                    candidate_drop = calculate_dc_voltage_drop(**drop_data)
                                else:
                                    drop_data["system"] = (
                                        "SINGLE_PHASE" if drop_kind == "AC_SINGLE_PHASE" else "THREE_PHASE_BALANCED"
                                    )
                                    candidate_drop = calculate_ac_voltage_change(**drop_data)
                                item["voltage_drop_pct"] = candidate_drop["voltage_change_pct"]
                            evaluated_rows.append(item)
                        ranking = rank_conductor_candidates(
                            evaluated_rows,
                            correction_factors=factors,
                            design_current_a=row["design_current_a"],
                            protective_device_rating_a=row["protective_device_rating_a"],
                            conventional_operating_current_a=row.get("conventional_operating_current_a"),
                            conventional_operating_factor=row.get("conventional_operating_factor"),
                            maximum_voltage_drop_pct=row["maximum_voltage_drop_pct"],
                            required_short_circuit_section_mm2=adiabatic["required_section_mm2"],
                            normative_evidence=evidence,
                        )
                    state = _overall(
                        ampacity["release_status"], overload["release_status"],
                        protection["release_status"], candidate["release_status"],
                        (ranking or {}).get("status", "PASS"),
                    )
                    circuit_results[cid] = {
                        **row, "release_status": state, "ampacity": ampacity,
                        "overload_coordination": overload, "protection_coordination": protection,
                        "adiabatic_short_circuit": adiabatic, "fault_current_study": fault_result,
                        "minimum_fault_current_study": minimum_fault_result,
                        "voltage_drop_study": voltage_drop_result, "candidate": candidate,
                        "candidate_ranking": ranking,
                    }
                scope_ok = bool(complete and len(circuit_results) == int(declared_count))
                aggregate = _overall(*(row["release_status"] for row in circuit_results.values()))
                if not scope_ok:
                    aggregate = "HOLD"
                studies["conductor_protection"] = {
                    "release_status": aggregate, "circuits": circuit_results,
                    "declared_total_circuits": int(declared_count),
                    "registered_circuits": len(circuit_results), "scope_complete": scope_ok,
                }
                st.success(f"{len(circuit_results)} circuito(s) calculado(s). Liberación: {aggregate}")
                st.dataframe(pd.DataFrame([
                    {"Circuito": cid, "Dominio": row["circuit_domain"], "Estado": row["release_status"],
                     "Iz corregida (A)": row["ampacity"]["corrected_ampacity_a"],
                     "S adiabática (mm²)": row["adiabatic_short_circuit"]["required_section_mm2"]}
                    for cid, row in circuit_results.items()
                ]), width="stretch", hide_index=True)
                if not scope_ok:
                    st.warning("Alcance incompleto: revisa el total de circuitos y confirma que todos están incluidos.")
            except (ValueError, TypeError, KeyError) as exc:
                st.error(f"Estudio no guardado: {exc}")

        with st.expander("Fusible gPV y selectividad", expanded=False):
            with st.form("ese-engineering-gpv-selectivity-form"):
                gpv_json = st.text_area("Fusible gPV JSON", height=120, placeholder='{"fuse_category":"gPV","fuse_rated_current_a":15,"module_maximum_series_fuse_a":15,"string_design_current_a":11,"string_cold_voc_v":35,"fuse_rated_voltage_dc_v":100,"maximum_reverse_fault_current_a":20,"fuse_breaking_capacity_dc_a":10000,"normative_evidence":{}}')
                selectivity_json = st.text_area("Selectividad JSON", height=160, placeholder='{"downstream_curve":[{"current_a":10,"time_s":10,"time_min_s":9,"time_max_s":11},{"current_a":100,"time_s":0.1,"time_min_s":0.09,"time_max_s":0.11}],"upstream_curve":[{"current_a":10,"time_s":30,"time_min_s":28,"time_max_s":32},{"current_a":100,"time_s":1,"time_min_s":0.9,"time_max_s":1.1}],"fault_current_range_a":[10,100],"minimum_time_separation_s":0.2,"curve_evidence":{"downstream_document":"Downstream OEM curve","downstream_revision":"Revision","upstream_document":"Upstream OEM curve","upstream_revision":"Revision","source_url":"URL","page_or_curve_id":"Curve ID","curve_tolerance_reference":"OEM tolerance envelope table","settings_reference":"Device settings schedule","tolerance_envelope_reviewed":false,"reviewed_by_engineering":false,"reviewer_id":"ID","review_date":"AAAA-MM-DD"}}')
                extra_submit = st.form_submit_button("Evaluar gPV y selectividad")
            if extra_submit:
                try:
                    if gpv_json.strip():
                        data = _parse_object(gpv_json, "gPV")
                        studies["pv_string_fuse"] = check_gpv_string_fuse(**data)
                    if selectivity_json.strip():
                        studies["protection_selectivity"] = check_time_current_selectivity(**_parse_object(selectivity_json, "Selectividad"))
                    st.success("Estudios ejecutados.")
                    if studies.get("pv_string_fuse"):
                        _show_result(studies["pv_string_fuse"])
                    if studies.get("protection_selectivity"):
                        _show_result(studies["protection_selectivity"])
                except (ValueError, TypeError, KeyError) as exc:
                    st.error(str(exc))

    with tabs[1]:
        st.subheader("Despacho temporal de batería")
        with st.form("ese-engineering-bess-dispatch-form"):
            raw = st.text_area("Despacho BESS JSON", height=250, placeholder='{"profile":[{"duration_h":1,"pv_dc_power_w":150,"load_ac_power_w":80,"dc_load_power_w":0}],"nominal_energy_kwh":1.28,"initial_soc_pct":90,"minimum_soc_pct":20,"maximum_soc_pct":100,"inverter_efficiency_pct":90,"mppt_efficiency_pct":95,"battery_charge_efficiency_pct":95,"battery_discharge_efficiency_pct":95,"battery_voltage_min_v":10.8,"maximum_charge_current_a":20,"maximum_discharge_current_a":80,"engineering_evidence":{}}')
            submitted = st.form_submit_button("Simular SOC y energía no servida", type="primary")
        if submitted:
            try:
                studies["battery_dispatch"] = simulate_battery_dispatch(**_parse_object(raw, "Despacho BESS"))
                _show_result(studies["battery_dispatch"])
                st.dataframe(pd.DataFrame(studies["battery_dispatch"]["steps"]), width="stretch", hide_index=True)
            except (ValueError, TypeError, KeyError) as exc:
                st.error(str(exc))

        with st.expander("Modelo dinámico ECM 2RC y arranque de motor", expanded=False):
            with st.form("ese-engineering-bess-motor-form"):
                pulse_json = st.text_area("Pulso batería ECM 2RC JSON", height=150, placeholder='{"open_circuit_voltage_v":12.8,"minimum_terminal_voltage_v":10.8,"ohmic_resistance_ohm":0.01,"branch_1_resistance_ohm":0.005,"branch_1_capacitance_f":3000,"branch_2_resistance_ohm":0.01,"branch_2_capacitance_f":10000,"current_profile":[{"duration_s":5,"current_a":80}]}')
                motor_json = st.text_area("Motor/arranque JSON", height=180, placeholder='{"mechanical_output_power_w":750,"efficiency_pct":90,"power_factor":0.8,"line_voltage_v":230,"phase_count":1,"measured_or_oem_starting_current_a":40,"starting_duration_s":1.2,"supply_voltage_v":230,"inverter_surge_current_limit_a":100,"inverter_surge_apparent_power_limit_va":10000,"inverter_surge_duration_limit_s":5,"motor_start_power_factor":0.55,"evidence":{}}')
                motor_submit = st.form_submit_button("Evaluar dinámica BESS y arranque")
            if motor_submit:
                try:
                    if pulse_json.strip():
                        studies["battery_pulse_2rc"] = simulate_battery_pulse_2rc(**_parse_object(pulse_json, "ECM 2RC"))
                        _show_result(studies["battery_pulse_2rc"])
                    if motor_json.strip():
                        data = _parse_object(motor_json, "Arranque de motor")
                        nominal = motor_rated_line_current_a(**{key: data[key] for key in ("mechanical_output_power_w", "efficiency_pct", "power_factor", "line_voltage_v", "phase_count")})
                        event = evaluate_motor_start_event(**{key: data[key] for key in ("measured_or_oem_starting_current_a", "starting_duration_s", "supply_voltage_v", "phase_count", "inverter_surge_current_limit_a", "inverter_surge_apparent_power_limit_va", "inverter_surge_duration_limit_s", "motor_start_power_factor", "evidence") if key in data})
                        studies["motor_start"] = {"nominal_motor": nominal, **event}
                        _show_result(studies["motor_start"])
                except (ValueError, TypeError, KeyError) as exc:
                    st.error(str(exc))

    with tabs[2]:
        st.subheader("Puesta a tierra, desconexión automática y SPD")
        with st.form("ese-engineering-earth-spd-form"):
            earth_json = st.text_area("Protección TT o TN JSON", height=200, placeholder='{"scheme":"TT","earth_electrode_resistance_ohm":20,"residual_device_trip_current_a":0.03,"allowable_touch_voltage_v":25,"measured_trip_time_s":0.03,"maximum_disconnection_time_s":0.2,"normative_evidence":{"jurisdiction":"PE","standard":"CNE/NTP-IEC/IEC applicable","edition":"Edition","clause_or_table":"Clause/table","document":"Controlled test report","page":"Page","source_url":"URL","electrode_measurement_method":"Method","electrode_measurement_report":"RA test ID","residual_device_model":"RCD MPN","residual_device_test_report":"RCD test ID","protective_conductor_continuity_report":"PE test ID","equipotential_bonding_report":"Bonding test ID","reviewed_by_engineering":false,"reviewer_id":"ID","review_date":"AAAA-MM-DD"}}')
            spd_json = st.text_area("Coordinación SPD JSON", height=160, placeholder='{"maximum_continuous_system_voltage_v":100,"spd_maximum_continuous_operating_voltage_v":120,"spd_protection_level_up_v":1.5,"equipment_impulse_withstand_voltage_uw_v":2.5,"connection_lead_voltage_rise_v":0.2,"normative_evidence":{"jurisdiction":"PE","standard":"IEC 61643 and CNE applicable","edition":"Edition","clause_or_table":"Clause/table","document":"SPD data and calculation","page":"Page","source_url":"URL","spd_type":"Type and side AC/DC","system_earthing":"TT/TN/IT","risk_assessment_reference":"Risk study ID","backup_protection_reference":"Backup device MPN/document","installation_location":"Location","upstream_overcurrent_device_reference":"OCPD MPN/settings","reviewed_by_engineering":false,"reviewer_id":"ID","review_date":"AAAA-MM-DD"}}')
            submitted = st.form_submit_button("Evaluar puesta a tierra y SPD")
        if submitted:
            try:
                if earth_json.strip():
                    data = _parse_object(earth_json, "Tierra")
                    scheme = str(data.pop("scheme", "")).upper()
                    if scheme == "TT":
                        result = check_tt_earth_fault_protection(**data)
                    elif scheme == "TN":
                        result = check_tn_fault_loop_disconnection(**data)
                    else:
                        raise ValueError("scheme debe ser TT o TN. IT requiere su propio estudio de vigilancia de aislamiento y primera falla.")
                    studies["earth_fault_protection"] = {"scheme": scheme, **result}
                    _show_result(studies["earth_fault_protection"])
                if spd_json.strip():
                    studies["spd_coordination"] = check_spd_voltage_coordination(**_parse_object(spd_json, "SPD"))
                    _show_result(studies["spd_coordination"])
            except (ValueError, TypeError, KeyError) as exc:
                st.error(str(exc))

    with tabs[3]:
        st.subheader("Derating OEM y límites ambientales")
        with st.form("ese-engineering-thermal-form"):
            raw = st.text_area("Curva/ambiente OEM JSON", height=240, placeholder='{"mpn":"MPN exacto","mode":"1D","operating_temperature_c":40,"site_altitude_m":2500,"curve_points":[{"ambient_temperature_c":25,"available_output_factor":1.0},{"ambient_temperature_c":50,"available_output_factor":0.8}],"minimum_ambient_temperature_c":-10,"maximum_ambient_temperature_c":50,"maximum_site_altitude_m":4000,"relative_humidity_pct":60,"maximum_relative_humidity_pct":95,"evidence":{"manufacturer":"OEM","mpn":"MPN exacto","document":"Manual","revision":"A","page_or_curve_id":"Curva 1","source_url":"URL","reviewed_by_engineering":false,"reviewer_id":"ID","review_date":"AAAA-MM-DD"}}')
            submitted = st.form_submit_button("Evaluar curva y entorno OEM")
        if submitted:
            try:
                data = _parse_object(raw, "Derating")
                mpn = str(data.pop("mpn")).strip()
                mode = str(data.pop("mode", "1D")).upper()
                points = data.pop("curve_points")
                evidence = data.pop("evidence")
                if str(evidence.get("mpn") or "").strip().casefold() != mpn.casefold():
                    raise ValueError("El MPN del expediente OEM debe coincidir exactamente con el MPN del estudio.")
                operating_temperature = data.pop("operating_temperature_c")
                site_altitude = data.pop("site_altitude_m")
                if mode == "1D":
                    curve = interpolate_oem_derating_curve(operating_value=operating_temperature, curve_points=points, axis_name="ambient_temperature_c", curve_evidence=evidence)
                elif mode == "2D":
                    curve = interpolate_oem_derating_surface(operating_value_x=operating_temperature, operating_value_y=site_altitude, surface_points=points, axis_x_name="ambient_temperature_c", axis_y_name="altitude_m", surface_evidence=evidence)
                else:
                    raise ValueError("mode debe ser 1D o 2D")
                environment = check_environmental_limits(
                    ambient_temperature_c=data.pop("ambient_temperature_c", operating_temperature),
                    minimum_ambient_temperature_c=data.pop("minimum_ambient_temperature_c"),
                    maximum_ambient_temperature_c=data.pop("maximum_ambient_temperature_c"),
                    site_altitude_m=site_altitude,
                    maximum_site_altitude_m=data.pop("maximum_site_altitude_m"),
                    relative_humidity_pct=data.pop("relative_humidity_pct"),
                    maximum_relative_humidity_pct=data.pop("maximum_relative_humidity_pct"),
                    evidence=evidence,
                )
                result = {"release_status": _overall(curve.get("release_status", "HOLD"), environment.get("release_status", "HOLD")), "curve": curve, "environment": environment}
                thermal = studies.setdefault("thermal_derating", {"by_mpn": {}})
                thermal.setdefault("by_mpn", {})[mpn] = result
                thermal["release_status"] = _overall(*(item["release_status"] for item in thermal["by_mpn"].values()))
                _show_result(result)
            except (ValueError, TypeError, KeyError) as exc:
                st.error(str(exc))

    with tabs[4]:
        st.subheader("Cotizaciones, BOM y TCO / LCOE")
        with st.form("ese-engineering-economics-form"):
            quotes_json = st.text_area("Cotizaciones por MPN JSON", height=220, placeholder='[{"manufacturer":"OEM","mpn":"MPN exacto","supplier":"Proveedor","quantity":1,"unit_price":1000,"currency":"PEN","quote_date":"2026-12-01","valid_until":"2026-12-31","delivery_country":"PE","stock_status":"IN_STOCK","lead_time_days":10,"as_of_date":"2026-12-13","offer_reference":"OFERTA-001","source_url":"URL","incoterm":"DAP","incoterm_location":"Lima, Peru","freight_included":true,"freight_cost_pen":null,"taxes_included":true,"import_taxes_pen":null,"warranty_months":24,"evidence_reviewed":false}]')
            lifecycle_json = st.text_area("TCO/LCOE JSON", height=230, placeholder='{"initial_capex_pen":10000,"annual_opex_pen":[100,100],"annual_maintenance_pen":[50,50],"annual_energy_delivered_kwh":[1000,950],"discount_rate_pct":8,"replacement_events":[{"year":10,"cost_pen":3000}],"residual_value_pen":0,"cashflow_basis":"REAL","scenario_id":"PERU-OFFGRID-01","evidence":{"capex_source":"cotizaciones","opex_basis":"estimación","maintenance_basis":"plan O&M","annual_energy_calculation_source":"simulación PV","currency_fx_basis":"PEN real 2026","cashflow_basis":"REAL","base_year":"2026","energy_boundary":"bus AC cargas","price_basis":"PEN real; impuestos documentados","reviewed_by_finance_or_engineering":false,"reviewer_id":"ID","review_date":"AAAA-MM-DD"}}')
            submitted = st.form_submit_button("Auditar BOM y calcular TCO/LCOE")
        if submitted:
            try:
                if quotes_json.strip():
                    quote_rows = _parse_list(quotes_json, "Cotizaciones")
                    quote_mpns = [str(row.get("mpn") or "").strip().casefold() for row in quote_rows]
                    if len(quote_mpns) != len(set(quote_mpns)):
                        raise ValueError("Registra una oferta seleccionada por MPN en la BOM; las ofertas alternativas deben compararse antes de sumar.")
                    checked_quotes = [validate_bom_quote(**row) for row in quote_rows]
                    studies["commercial_bom"] = {"release_status": _overall(*(row["status"] for row in checked_quotes)), "quotes": checked_quotes, "landed_total_pen": sum(row["landed_total_pen"] for row in checked_quotes)}
                    _show_result(studies["commercial_bom"])
                if lifecycle_json.strip():
                    studies["lifecycle_economics"] = lifecycle_cost_analysis(**_parse_object(lifecycle_json, "TCO/LCOE"))
                    _show_result(studies["lifecycle_economics"])
            except (ValueError, TypeError, KeyError) as exc:
                st.error(str(exc))

    with tabs[5]:
        st.subheader("Matriz de cumplimiento por requisito")
        st.caption("No se interpreta automáticamente el texto de normas. El responsable aporta requisito, cláusula, evidencia, método y resultado revisado.")
        with st.form("ese-engineering-compliance-matrix-form"):
            jurisdiction = st.text_input("Jurisdicción", value=str(project.get("country") or "PE"))
            raw = st.text_area("Matriz JSON", height=320, placeholder='{"required_standard_ids":["NTP-IEC-60364-7-712-2025","CNE-UTILIZACION"],"rows":[{"requirement_id":"PE-PV-001","standard_id":"NTP-IEC-60364-7-712-2025","standard_edition":"2025","clause":"cláusula exacta","requirement":"requisito del proyecto","applicability":"APPLICABLE","outcome":"NOT_ASSESSED","evidence_reference":"","page_or_location":"","verification_method":"","reviewer_id":"","review_date":"","reviewed_by_engineering":false}]}')
            submitted = st.form_submit_button("Evaluar matriz normativa")
        if submitted:
            try:
                data = _parse_object(raw, "Matriz normativa")
                studies["compliance_matrix"] = evaluate_compliance_matrix(
                    rows=data.get("rows", []), jurisdiction=jurisdiction.strip(),
                    required_standard_ids=data.get("required_standard_ids", []),
                )
                _show_result(studies["compliance_matrix"])
            except (ValueError, TypeError, KeyError) as exc:
                st.error(str(exc))

    with tabs[6]:
        st.subheader("Secuencia física de la instalación")
        st.caption(
            "Diseño determinista del sistema eléctrico de potencia. La selección comercial se mantiene separada "
            "de la compatibilidad calculada y de la liberación de ingeniería."
        )
        st.markdown(
            """
            <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;margin:.2rem 0 .55rem">
              <div style="border:1px solid rgba(128,128,128,.35);border-radius:9px;padding:10px">
                <div style="font-size:.68rem;opacity:.7">01 · FV</div><div style="font-weight:650">Generación</div><div style="font-size:.78rem">Ns/Np, Voc, Vmp, Isc</div>
              </div>
              <div style="border:1px solid rgba(128,128,128,.35);border-radius:9px;padding:10px">
                <div style="font-size:.68rem;opacity:.7">02–03 · DC</div><div style="font-weight:650">Protección + BESS</div><div style="font-size:.78rem">Fusibles, seccionamiento, bus DC</div>
              </div>
              <div style="border:1px solid rgba(128,128,128,.35);border-radius:9px;padding:10px">
                <div style="font-size:.68rem;opacity:.7">04 · AC</div><div style="font-weight:650">Distribución</div><div style="font-size:.78rem">Tablero, ramales y cargas</div>
              </div>
              <div style="border:1px solid rgba(128,128,128,.35);border-radius:9px;padding:10px">
                <div style="font-size:.68rem;opacity:.7">05 · CONTROL</div><div style="font-weight:650">Medición</div><div style="font-size:.78rem">Fronteras eléctricas</div>
              </div>
            </div>
            <div style="border-left:3px solid rgba(80,130,175,.8);padding:.48rem .72rem;margin:.2rem 0 .65rem;background:rgba(128,128,128,.07);font-size:.82rem">
              <strong>06 · Red PE paralela:</strong> masas expuestas → bonding → barra PE → conductor PE → sistema de tierra.
              No es un conductor activo en serie.
            </div>
            """,
            unsafe_allow_html=True,
        )
        components = st.session_state.get("ese_components", {})
        selected_by_slot = {}
        initial_matrix = build_material_sequence_matrix(formulas=get_formulas())
        for row in initial_matrix["rows"]:
            slot_id = row["Rol"]
            selected_id = st.session_state.get(f"inverse-anchor-{slot_id}")
            if selected_id in components:
                selected_by_slot[slot_id] = components[selected_id]
        matrix = build_material_sequence_matrix(
            selected_components=selected_by_slot,
            formulas=get_formulas(),
        )
        required_count = matrix["counts"].get("REQUIRED", 0)
        mandatory_missing = sum(
            1 for row in matrix["rows"]
            if row["Aplicabilidad"] == "REQUIRED" and row["Estado de selección"] == "NOT_SELECTED"
        )
        candidate_hold = matrix["counts"].get("SELECTED_HOLD", 0)
        metrics = st.columns(3)
        metrics[0].metric("Materiales obligatorios", required_count)
        metrics[1].metric("Obligatorios sin selección", mandatory_missing)
        metrics[2].metric("MPN seleccionados en HOLD", candidate_hold)
        st.caption(
            "CONDITIONAL y OPTIONAL no se convierten en obligatorios por defecto. "
            "Un MPN seleccionado no obtiene PASS de ingeniería."
        )
        for stage in matrix["stages"]:
            with st.container(border=True):
                st.markdown(f"**{stage['sequence']:02d} · {stage['title']}**")
                st.caption(stage["flow"])
                st.caption(stage["purpose"])
                stage_rows = [
                    {
                        "Material": row["Material"],
                        "Necesidad": row["Aplicabilidad"],
                        "Selección actual": row["Selección"],
                        "Estado": row["Estado de selección"],
                        "Ecuaciones": row["Ecuaciones"],
                        "Estudios": row["Estudios"],
                    }
                    for row in stage["materials"]
                ]
                st.dataframe(pd.DataFrame(stage_rows), width="stretch", hide_index=True)
                st.caption("Criterios de cierre: " + " · ".join(stage["gate_ids"]))
        equation_ids = set()
        for row in matrix["rows"]:
            for entry in row["Ecuaciones"].split("; "):
                equation_id = entry.split(" · ", 1)[0].strip()
                if equation_id.startswith("EQ-"):
                    equation_ids.add(equation_id)
        formula_map = {item["id"]: item for item in get_formulas()}
        with st.expander("Ecuaciones vinculadas a la BOM", expanded=False):
            formula_rows = []
            for equation_id in sorted(equation_ids):
                formula = formula_map.get(equation_id)
                if not formula:
                    continue
                formula_rows.append({
                    "ID": equation_id,
                    "Disciplina": formula.get("domain"),
                    "Ecuación": formula.get("title"),
                    "Expresión": formula.get("equation"),
                    "Entradas necesarias": ", ".join(formula.get("inputs", [])),
                    "Salida": formula.get("output"),
                    "Implementación": formula.get("implementation_status"),
                    "Supuestos / límites": " ".join(formula.get("assumptions", [])),
                })
            if formula_rows:
                st.dataframe(pd.DataFrame(formula_rows), width="stretch", hide_index=True)
        st.markdown("**Secuencia de cálculo por circuito**")
        st.markdown(
            """
            1. Definir fuente/carga, tensión, corriente, longitud y régimen de operación.
            2. Determinar ampacidad tabulada y factores de corrección trazables.
            3. Calcular caída de tensión y pérdidas a temperatura de operación.
            4. Calcular corriente de falla máxima y mínima en el punto de instalación.
            5. Verificar soportabilidad adiabática, rating/poder de corte y curva de protección.
            6. Verificar coordinación, selectividad, tiempo de desconexión y compatibilidad OEM.
            7. Consolidar cada circuito en el unifilar y en la BOM.
            """
        )
        st.info(
            "No se asignan secciones, ratings, factores, constantes adiabáticas ni categorías por defecto. "
            "Los datos normativos y OEM que falten siguen en HOLD."
        )
        export = {"schema_version": matrix["schema_version"], "case_id": "NG-DEMO-165", "sequence": matrix}
        st.download_button(
            "Exportar matriz de materiales y ecuaciones (JSON)",
            data=json.dumps(export, ensure_ascii=False, indent=2),
            file_name="ng-demo-165-electrical-material-sequence.json",
            mime="application/json",
        )

    with tabs[7]:
        st.subheader("Demostrador de producto y contratos de datos")
        st.caption(
            "La carga patrón demuestra el flujo de aplicación: gemelo eléctrico, experimento reproducible, "
            "adquisición trazable y reconciliación modelo–medición."
        )
        repository_root = Path(__file__).resolve().parents[3]
        case_root = repository_root / "data" / "reference_cases" / "ng-demo-165"
        experiment_path = case_root / "experiments" / "ac-load-step-100w.json"
        baseline_path = case_root / "device_selection_baseline.json"
        try:
            experiment = json.loads(experiment_path.read_text(encoding="utf-8"))
            case_baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
            experiment_spec = case_baseline["experimental_load_test"]
        except (OSError, json.JSONDecodeError, KeyError) as exc:
            st.error(f"No se pudo cargar la especificación del experimento: {exc}")
        else:
            readiness = experiment_spec["data_readiness"]
            metrics = st.columns(4)
            metrics[0].metric("Carga patrón", "100 W")
            metrics[1].metric("Etapa activa", "900 s")
            metrics[2].metric("Energía ideal", "25 Wh")
            metrics[3].metric("Dataset medido", "0 observaciones")
            st.info(
                "Experimento PLANNED: contratos y secuencia definidos; todavía no ejecutado "
                "y sin mediciones reales registradas."
            )
            st.markdown("**Secuencia de ensayo**")
            st.dataframe(pd.DataFrame(experiment["load_schedule"]), width="stretch", hide_index=True)
            st.markdown("**Cobertura de adquisición por frontera eléctrica**")
            st.dataframe(pd.DataFrame(experiment_spec["measurement_coverage"]), width="stretch", hide_index=True)
            st.markdown("**Plan de adquisición por instrumento**")
            st.dataframe(
                pd.DataFrame([
                    {
                        "Activo": stream["asset_id"],
                        "Instrumento": stream.get("instrument_model") or "No seleccionado",
                        "Variables": ", ".join(stream["canonical_variable_ids"]),
                        "Estado": stream["status"],
                        "Cadencia verificada (s)": stream.get("verified_sample_interval_s"),
                    }
                    for stream in experiment["measurement_plan"]
                ]),
                width="stretch",
                hide_index=True,
            )
            st.markdown("**Estado de preparación de datos**")
            st.json(readiness)
            st.markdown(
                "**Jerarquía de identidad:** `tenant → project → site → system → asset → signal`  \n"
                "**Capas:** RAW → VALIDATED → CURATED → FEATURE_VIEW"
            )
            st.caption(
                "Cada observación debe registrar timestamp UTC, unidad, origen (MEASURED/CALCULATED/"
                "INFERRED/ASSUMED/SYNTHETIC), calidad, instrumento, calibración y procedencia. "
                "Los datos sintéticos nunca se presentan como mediciones."
            )
            st.download_button(
                "Exportar especificación del experimento (JSON)",
                data=json.dumps(experiment, ensure_ascii=False, indent=2),
                file_name="ng-demo-165-ac-load-step-experiment.json",
                mime="application/json",
            )
            st.download_button(
                "Exportar cobertura de telemetría (JSON)",
                data=json.dumps(
                    {
                        "data_contract_versions": case_baseline["product_demonstrator"]["data_contract_versions"],
                        "measurement_coverage": experiment_spec["measurement_coverage"],
                        "data_readiness": readiness,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                file_name="ng-demo-165-telemetry-coverage.json",
                mime="application/json",
            )

    st.divider()
    st.subheader("Expediente técnico del proyecto")
    export_payload = {
        "schema_version": "ese-engineering-studies-v1",
        "project_country": project.get("country", ""),
        "project_name": project.get("name", "Energy Systems Engine project"),
        "engineering_studies": studies,
    }
    try:
        export_json = json.dumps(export_payload, ensure_ascii=False, indent=2, allow_nan=False)
        st.download_button(
            "Exportar expediente de estudios (JSON)",
            data=export_json,
            file_name="ese_engineering_studies.json",
            mime="application/json",
            type="primary",
        )
    except (TypeError, ValueError) as exc:
        st.error(f"El expediente no es serializable; corrige valores no finitos o tipos no admitidos: {exc}")

    with st.form("ese-engineering-studies-import-form"):
        uploaded = st.file_uploader("Importar expediente de estudios versionado", type=["json"])
        import_submitted = st.form_submit_button("Validar e importar expediente")
    if import_submitted:
        if uploaded is None:
            st.warning("Selecciona un expediente JSON.")
        else:
            try:
                imported = _parse_object(uploaded.getvalue().decode("utf-8"), "Expediente")
                if imported.get("schema_version") != "ese-engineering-studies-v1":
                    raise ValueError("Versión de expediente desconocida o incompatible.")
                imported_studies = imported.get("engineering_studies")
                if not isinstance(imported_studies, dict):
                    raise ValueError("El expediente no contiene un objeto engineering_studies.")
                project["engineering_studies"] = imported_studies
                if imported.get("project_country"):
                    project["country"] = str(imported["project_country"]).strip().upper()
                st.success("Expediente importado en la sesión. Revisa la jurisdicción, los MPN y la vigencia de las evidencias antes de reutilizarlo.")
                st.rerun()
            except (UnicodeDecodeError, ValueError, TypeError) as exc:
                st.error(f"Expediente rechazado: {exc}")

    st.markdown("**Regla de ingeniería:** cada estudio aplica sólo a sus entradas y alcance declarados. La falta de datos no se transforma en cero ni en aprobación; las curvas OEM y tablas normativas no se extrapolan ni se inventan.")
