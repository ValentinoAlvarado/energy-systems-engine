from __future__ import annotations

import math
from typing import Any

import streamlit as st

from apps.web.views.storage_conversion import (
    _attrs,
    _select_component,
    _validate_attribute_units,
)
from energy_engine.physics.conductors.voltage_drop import evaluate_conductor_equation
from energy_engine.physics.pv.variable_catalog import resolve_equation_inputs


def _number(raw: str, label: str) -> float:
    token = str(raw).strip().replace(",", ".")
    if not token:
        raise ValueError(f"Falta el valor requerido: {label}.")
    try:
        value = float(token)
    except ValueError as exc:
        raise ValueError(f"{label}: introduce un valor numérico válido.") from exc
    if not math.isfinite(value):
        raise ValueError(f"{label}: el valor debe ser finito.")
    return value


def _positive_integer(raw: str, label: str) -> int:
    token = str(raw).strip()
    try:
        value = int(token)
    except ValueError as exc:
        raise ValueError(f"{label}: introduce un entero positivo.") from exc
    if value < 1:
        raise ValueError(f"{label}: introduce un entero positivo.")
    return value


def render_conductor_design_page() -> None:
    st.header("Conductores · caída de tensión y pérdidas")
    st.caption(
        "Modelos físicos para DC de dos conductores, AC monofásica y AC trifásica equilibrada. "
        "La sección, longitud y paralelismo son decisiones explícitas del diseñador."
    )

    project = st.session_state.setdefault("ese_project", {})
    saved = project.setdefault("conductor_design_inputs", {})
    components = st.session_state.get("ese_components", {})
    cable_id = _select_component(
        components,
        "Cable / conductor registrado",
        {"cable"},
        "conductor-design-cable",
    )
    cable = components.get(cable_id, {}) if cable_id else {}
    attributes = _validate_attribute_units(_attrs(components, cable_id))

    st.subheader("1. Geometría, corriente y temperatura del escenario")
    system_options = {
        "Seleccionar sistema": None,
        "DC · ida y retorno": "DC",
        "AC · monofásico": "SINGLE_PHASE",
        "AC · trifásico equilibrado": "THREE_PHASE_BALANCED",
    }
    system_label = st.selectbox(
        "Sistema eléctrico",
        list(system_options),
        index=0,
        key="conductor-design-system",
    )
    system = system_options[system_label]

    with st.form("conductor-design-inputs"):
        c1, c2, c3 = st.columns(3)
        length_raw = c1.text_input(
            "Longitud física de un trayecto (m)",
            value=str(saved.get("cable_length_m", "")),
        )
        section_raw = c2.text_input(
            "Sección elegida por conductor (mm²)",
            value=str(saved.get("conductor_cross_section_mm2", "")),
        )
        parallel_raw = c3.text_input(
            "Conductores paralelos por polo/fase",
            value=str(saved.get("parallel_conductor_runs_per_pole", "")),
        )
        c4, c5, c6 = st.columns(3)
        current_raw = c4.text_input(
            "Corriente de diseño RMS (A)",
            value=str(saved.get("design_current_a", "")),
        )
        voltage_raw = c5.text_input(
            "Tensión nominal del circuito (V)",
            value=str(saved.get("circuit_nominal_voltage_v", "")),
        )
        temperature_raw = c6.text_input(
            "Temperatura de operación del conductor (°C)",
            value=str(saved.get("conductor_operating_temperature_c", "")),
        )

        if system in {"SINGLE_PHASE", "THREE_PHASE_BALANCED"}:
            st.markdown("**Condiciones AC**")
            c7, c8 = st.columns(2)
            pf_raw = c7.text_input(
                "Factor de potencia (0–1]",
                value=str(saved.get("power_factor", "")),
            )
            pf_options = ["Seleccionar", "LAGGING", "LEADING"]
            saved_pf_characteristic = saved.get("power_factor_characteristic")
            pf_index = pf_options.index(saved_pf_characteristic) if saved_pf_characteristic in {"LAGGING", "LEADING"} else 0
            pf_characteristic = c8.selectbox(
                "Carácter del factor de potencia",
                pf_options,
                index=pf_index,
                help="LAGGING = inductivo; LEADING = capacitivo. Debes seleccionar el carácter real del escenario.",
            )
            pf_source = st.text_input(
                "Fuente / condición del factor de potencia",
                value=saved.get("power_factor_source", ""),
                help="Identifica medición, carga o curva OEM y punto operativo.",
            )
        else:
            pf_raw = ""
            pf_characteristic = "LAGGING"
            pf_source = ""

        submitted = st.form_submit_button("Calcular variación de tensión y pérdidas", type="primary")

    if submitted:
        try:
            design = {
                "cable_length_m": _number(length_raw, "longitud del trayecto"),
                "conductor_cross_section_mm2": _number(section_raw, "sección del conductor"),
                "parallel_conductor_runs_per_pole": _positive_integer(
                    parallel_raw, "conductores paralelos por polo/fase"
                ),
                "design_current_a": _number(current_raw, "corriente de diseño"),
                "circuit_nominal_voltage_v": _number(voltage_raw, "tensión nominal"),
                "conductor_operating_temperature_c": _number(
                    temperature_raw, "temperatura de operación del conductor"
                ),
            }
            if design["cable_length_m"] <= 0:
                raise ValueError("La longitud del trayecto debe ser mayor que cero.")
            if design["conductor_cross_section_mm2"] <= 0:
                raise ValueError("La sección del conductor debe ser mayor que cero.")
            if design["design_current_a"] < 0:
                raise ValueError("La corriente de diseño no puede ser negativa.")
            if design["circuit_nominal_voltage_v"] <= 0:
                raise ValueError("La tensión nominal debe ser mayor que cero.")
            if system is None:
                raise ValueError("Selecciona el sistema DC, AC monofásico o AC trifásico equilibrado.")
            if system in {"SINGLE_PHASE", "THREE_PHASE_BALANCED"}:
                power_factor = _number(pf_raw, "factor de potencia")
                if pf_characteristic not in {"LAGGING", "LEADING"}:
                    raise ValueError("Selecciona LAGGING o LEADING según el comportamiento de la carga.")
                if not 0 < power_factor <= 1:
                    raise ValueError("El factor de potencia debe estar en el intervalo (0, 1].")
                if not pf_source.strip():
                    raise ValueError("Indica la fuente y condición del factor de potencia.")
                design["power_factor"] = power_factor
                design["power_factor_characteristic"] = pf_characteristic
            saved = {
                **design,
                "power_factor_source": pf_source.strip(),
            }
            project["conductor_design_inputs"] = saved
            st.session_state["ese_project"] = project

            equation_id = {
                "DC": "EQ-CABLE-001",
                "SINGLE_PHASE": "EQ-CABLE-005",
                "THREE_PHASE_BALANCED": "EQ-CABLE-006",
            }[system]
            resolution_design = dict(design)
            if system in {"SINGLE_PHASE", "THREE_PHASE_BALANCED"}:
                resolution_design["power_factor"] = {
                    "value": design["power_factor"],
                    "unit": "—",
                    "provenance": {
                        "source_or_measurement": pf_source.strip(),
                        "condition": "AC operating scenario supplied by project designer",
                    },
                }
            resolved = resolve_equation_inputs(
                equation_id,
                design_inputs=resolution_design,
                component_attributes=attributes,
            )
            if resolved.get("status") != "READY":
                st.error("No se ejecuta el cálculo: faltan entradas o evidencia OEM verificada.")
                st.dataframe(
                    [
                        {
                            "Variable": variable_id,
                            "Estado": item.get("status"),
                            "Valor": item.get("value"),
                            "Motivo": item.get("reason"),
                            "Unidad esperada": item.get("unit"),
                        }
                        for variable_id, item in resolved.get("inputs", {}).items()
                        if item.get("status") != "READY"
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
                st.write(
                    {
                        "Faltantes": resolved.get("missing", []),
                        "Sin verificar": resolved.get("unverified", []),
                        "Fallos": resolved.get("failed", []),
                    }
                )
            else:
                values = {
                    variable_id: item["value"]
                    for variable_id, item in resolved["inputs"].items()
                }
                calculation = evaluate_conductor_equation(equation_id, values)
                if calculation.get("status") != "PASS":
                    st.error("El modelo no pudo completarse con los datos suministrados.")
                    st.json(calculation)
                else:
                    details = calculation["details"]
                    st.subheader("2. Resultado del modelo físico")
                    m1, m2, m3 = st.columns(3)
                    m1.metric(
                        "Variación de tensión",
                        f"{details['voltage_change_v']:.6g} V",
                    )
                    m2.metric(
                        "Variación relativa",
                        f"{details['voltage_change_pct']:.6g} %",
                    )
                    m3.metric(
                        "Pérdidas resistivas",
                        f"{details['resistive_losses_w']:.6g} W",
                    )
                    st.dataframe(
                        [
                            {"Magnitud": "Resistividad a temperatura de operación", "Valor": details["resistivity_at_operating_temperature_ohm_m"], "Unidad": "Ω·m"},
                            {"Magnitud": "Resistencia equivalente del circuito/fase", "Valor": details.get("circuit_resistance_ohm", details.get("resistance_phase_or_loop_ohm")), "Unidad": "Ω"},
                            {"Magnitud": "Corriente", "Valor": details["current_a"], "Unidad": "A"},
                            {"Magnitud": "Longitud de un trayecto", "Valor": details["length_one_way_m"], "Unidad": "m"},
                            {"Magnitud": "Conductores paralelos", "Valor": details.get("parallel_runs_per_pole", details.get("parallel_runs_per_phase")), "Unidad": "1"},
                        ],
                        use_container_width=True,
                        hide_index=True,
                    )
                    if details["voltage_change_v"] < 0:
                        st.warning(
                            "El modelo fasorial aproxima una elevación de tensión por el término reactivo; "
                            "no interpretes el valor negativo como una caída positiva."
                        )
                    st.success(
                        f"{equation_id} ejecutada. Esto valida el cálculo físico con las entradas disponibles, "
                        "no la sección reglamentaria del conductor."
                    )
                    with st.expander("Entradas resueltas y procedencia"):
                        st.json(resolved)
                        st.json(calculation)

        except ValueError as exc:
            st.error(str(exc))

    st.divider()
    st.subheader("3. Datos de material/OEM del cable")
    st.caption(
        "Para ejecutar los modelos se necesitan valores verificados de resistividad, coeficiente térmico "
        "y temperatura de referencia. En AC también se necesita la reactancia efectiva de la geometría instalada."
    )
    if cable_id:
        st.write(
            f"**Cable seleccionado:** {cable.get('manufacturer') or 'Fabricante no indicado'} · "
            f"{cable.get('model') or 'Modelo no indicado'}"
        )
        audit = []
        for item in attributes:
            name = item.get("name") or item.get("attribute_id")
            if name in {
                "conductor_resistivity_ohm_m",
                "conductor_temperature_coefficient_per_k",
                "conductor_resistivity_reference_temperature_c",
                "reactance_ohm_per_km",
                "conductor_cross_section_mm2",
            }:
                provenance = item.get("provenance")
                audit.append(
                    {
                        "Atributo": name,
                        "Valor": item.get("value"),
                        "Unidad": item.get("unit"),
                        "Condición": item.get("condition"),
                        "Verificación": item.get("verification_status", "UNVERIFIED_CANDIDATE"),
                        "Fuente": provenance.get("source") if isinstance(provenance, dict) else None,
                        "Revisión": provenance.get("revision") if isinstance(provenance, dict) else None,
                        "Página/sección": provenance.get("page_or_section") if isinstance(provenance, dict) else None,
                    }
                )
        st.dataframe(audit, use_container_width=True, hide_index=True)
    else:
        st.info("Registra y selecciona un cable para ver sus propiedades de material y la evidencia asociada.")

    st.warning(
        "Alcance: estos modelos no dimensionan ampacidad, aislamiento, soportabilidad ante cortocircuito, "
        "capacidad de interrupción, coordinación de protecciones ni cumplimiento normativo. Tampoco "
        "aplican límites universales de caída de tensión. La reactancia debe representar la geometría "
        "real del circuito, especialmente cuando hay conductores en paralelo."
    )
