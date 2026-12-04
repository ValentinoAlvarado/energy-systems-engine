from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from energy_engine.physics.pv.solar_equations import evaluate_pv_equation
from energy_engine.physics.pv.variable_catalog import (
    get_solar_variables,
    resolve_equation_inputs,
)

_EQUATIONS = [
    ("EQ-PV-001", "Potencia MPP"),
    ("EQ-PV-002", "Temperatura de célula por NOCT"),
    ("EQ-PV-003", "Voc corregida por temperatura"),
    ("EQ-PV-004", "Voc de string en frío"),
    ("EQ-PV-005", "Isc del arreglo"),
    ("EQ-PV-006", "Potencia DC FV estimada del arreglo"),
    ("EQ-PV-007", "Vmp del string en caliente"),
    ("EQ-PV-008", "Corriente normativa de diseño FV"),
]


def _optional_float(raw: str) -> float | None:
    token = raw.strip()
    if not token:
        return None
    try:
        return float(token.replace(",", "."))
    except ValueError as exc:
        raise ValueError(f"Valor numérico inválido: {raw}") from exc


def _component_label(component: dict[str, Any]) -> str:
    return (
        f"{component.get('manufacturer') or 'Fabricante no indicado'} · "
        f"{component.get('model') or 'Modelo no indicado'} "
        f"[{component.get('category') or 'Componente'}]"
    )


def _run_equation(
    equation_id: str,
    design: dict[str, Any],
    attributes: list[dict[str, Any]],
    derived_values: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    measured = {}
    if design.get("cell_temperature_measured_c") is not None:
        measured["cell_temperature_measured_c"] = design["cell_temperature_measured_c"]
    resolved = resolve_equation_inputs(
        equation_id,
        design_inputs=design,
        component_attributes=attributes,
        site_conditions=design,
        scenario_values=design,
        measurements=measured,
        derived_values=derived_values or {},
    )
    if resolved["status"] != "READY":
        return resolved, None
    values = {
        key: value["value"]
        for key, value in resolved["inputs"].items()
    }
    return resolved, evaluate_pv_equation(equation_id, values)


def render_pv_design_page() -> None:
    st.header("Configuración y cálculo fotovoltaico")
    st.caption(
        "Las decisiones del arreglo se guardan en el proyecto. Los parámetros OEM "
        "permanecen asociados a cada equipo y solo entran en cálculos cuando están verificados."
    )

    project = st.session_state.setdefault("ese_project", {})
    design = project.setdefault("solar_design_inputs", {})
    calculated_outputs = project.setdefault("calculated_outputs", {})
    # Never let a prior successful run survive a changed or incomplete PV configuration.
    calculated_outputs.pop("pv_dc_power_estimate_w", None)

    st.subheader("1. Variables que controla el diseñador")
    st.caption(
        "Nₛ y Nₚ son decisiones de arquitectura del arreglo: no se leen del datasheet "
        "del módulo ni se asignan automáticamente."
    )
    with st.form("solar-design-inputs"):
        c1, c2 = st.columns(2)
        series_count = c1.number_input(
            "Módulos en serie por string (Nₛ)",
            min_value=1,
            max_value=10_000,
            value=int(design.get("series_module_count") or 1),
            step=1,
        )
        parallel_count = c2.number_input(
            "Strings en paralelo (Nₚ)",
            min_value=1,
            max_value=10_000,
            value=int(design.get("parallel_string_count") or 1),
            step=1,
        )
        st.markdown("**Condiciones de sitio y diseño**")
        c3, c4, c5 = st.columns(3)
        min_cell_temp = c3.text_input(
            "Temperatura mínima de célula de diseño (°C)",
            value="" if design.get("design_cell_temperature_c") is None else str(design["design_cell_temperature_c"]),
        )
        ambient_temp = c4.text_input(
            "Temperatura ambiente del escenario (°C)",
            value="" if design.get("ambient_temperature_c") is None else str(design["ambient_temperature_c"]),
        )
        irradiance = c5.text_input(
            "Irradiancia del escenario (W/m²)",
            value="" if design.get("irradiance_w_m2") is None else str(design["irradiance_w_m2"]),
        )
        c6, c7, c8 = st.columns(3)
        operating_temp = c6.text_input(
            "Temperatura máxima de célula del escenario (°C)",
            value="" if design.get("maximum_cell_temperature_c") is None else str(design["maximum_cell_temperature_c"]),
        )
        measured_cell_temp = c7.text_input(
            "Temperatura de célula medida (°C)",
            value="" if design.get("cell_temperature_measured_c") is None else str(design["cell_temperature_measured_c"]),
        )
        loss_factor = c8.text_input(
            "Factor de pérdidas FV (0–1)",
            value="" if design.get("pv_loss_factor") is None else str(design["pv_loss_factor"]),
            help="Obligatorio para EQ-PV-006. Debe calcularse desde pérdidas explícitas; no se propone un valor genérico.",
        )
        st.markdown("**Variables controladas en conductores y almacenamiento**")
        c9, c10, c11 = st.columns(3)
        cable_length = c9.text_input(
            "Longitud de un trayecto de cable (m)",
            value="" if design.get("cable_length_m") is None else str(design["cable_length_m"]),
        )
        cable_section = c10.text_input(
            "Sección seleccionada del conductor (mm²)",
            value="" if design.get("conductor_cross_section_mm2") is None else str(design["conductor_cross_section_mm2"]),
        )
        design_current = c11.text_input(
            "Corriente de diseño del circuito (A)",
            value="" if design.get("design_current_a") is None else str(design["design_current_a"]),
        )
        c12, c13 = st.columns(2)
        dod = c12.text_input(
            "DoD elegido para diseño (%)",
            value="" if design.get("depth_of_discharge_pct") is None else str(design["depth_of_discharge_pct"]),
            help="La DoD elegida debe respetar el límite OEM/BMS verificado.",
        )
        design_note = c13.text_input(
            "Nota/escenario de diseño",
            value=design.get("scenario_note", ""),
        )
        saved = st.form_submit_button("Guardar variables de diseño", type="primary")

    if saved:
        try:
            updates = {
                "series_module_count": int(series_count),
                "parallel_string_count": int(parallel_count),
                "design_cell_temperature_c": _optional_float(min_cell_temp),
                "ambient_temperature_c": _optional_float(ambient_temp),
                "irradiance_w_m2": _optional_float(irradiance),
                "maximum_cell_temperature_c": _optional_float(operating_temp),
                "cell_temperature_measured_c": _optional_float(measured_cell_temp),
                "pv_loss_factor": _optional_float(loss_factor),
                "cable_length_m": _optional_float(cable_length),
                "conductor_cross_section_mm2": _optional_float(cable_section),
                "design_current_a": _optional_float(design_current),
                "depth_of_discharge_pct": _optional_float(dod),
                "scenario_note": design_note.strip(),
            }
            if updates["pv_loss_factor"] is not None and not 0 <= updates["pv_loss_factor"] <= 1:
                raise ValueError("El factor de pérdidas FV debe estar entre 0 y 1.")
            for key in ("cable_length_m", "conductor_cross_section_mm2", "design_current_a"):
                if updates[key] is not None and updates[key] <= 0:
                    raise ValueError(f"{key} debe ser mayor que cero.")
            if updates["depth_of_discharge_pct"] is not None and not 0 <= updates["depth_of_discharge_pct"] <= 100:
                raise ValueError("La DoD debe estar entre 0 y 100 %.")
            design.update(updates)
            project["solar_design_inputs"] = design
            st.session_state["ese_project"] = project
            st.success("Variables de diseño guardadas en el proyecto.")
        except ValueError as exc:
            st.error(str(exc))

    st.dataframe(
        [
            {"Variable": "Módulos en serie (Nₛ)", "Valor": design.get("series_module_count"), "Origen": "Diseño del usuario", "Ecuación": "EQ-PV-004"},
            {"Variable": "Strings en paralelo (Nₚ)", "Valor": design.get("parallel_string_count"), "Origen": "Diseño del usuario", "Ecuación": "EQ-PV-005"},
            {"Variable": "Temperatura mínima de célula", "Valor": design.get("design_cell_temperature_c"), "Origen": "Condición de diseño", "Ecuación": "EQ-PV-003 / EQ-PV-004"},
            {"Variable": "Factor de pérdidas FV", "Valor": design.get("pv_loss_factor"), "Origen": "Presupuesto de pérdidas del proyecto", "Ecuación": "EQ-PV-006"},
        ],
        use_container_width=True,
        hide_index=True,
    )

    st.divider()
    st.subheader("2. Parámetros OEM que se extraen de fichas técnicas")
    variables = get_solar_variables()
    groups = [
        ("Parámetros extraíbles de datasheet", [v for v in variables if v.get("extract_from_datasheet")]),
        ("Condiciones de sitio, medición o variables calculadas", [v for v in variables if not v.get("extract_from_datasheet") and v.get("source_role") not in {"project_design_choice"}]),
    ]
    for title, items in groups:
        with st.expander(f"{title} · {len(items)} variables", expanded=False):
            st.dataframe(
                [
                    {
                        "Variable": item["label"],
                        "ID": item["id"],
                        "Unidad": item.get("unit"),
                        "Clase": item.get("variable_class"),
                        "Rol": item["source_role"],
                        "Ecuaciones": ", ".join(item.get("equation_refs", [])),
                        "Extracción": "Sí, como candidato" if item["extract_from_datasheet"] else "No",
                    }
                    for item in items
                ],
                use_container_width=True,
                hide_index=True,
            )

    st.divider()
    st.subheader("3. Ejecutar ecuaciones con un módulo FV registrado")
    components = st.session_state.get("ese_components", {})
    module_options = {
        key: value
        for key, value in components.items()
        if any(
            attribute.get("name") in {
                "voc_v", "isc_a", "vmp_v", "imp_a",
                "temperature_coefficient_voc_per_k",
            }
            for attribute in value.get("attributes", [])
        )
    }
    if not module_options:
        st.info(
            "Registra un módulo FV en Catálogo de componentes y asígnale los atributos "
            "extraídos/verificados de su datasheet para habilitar los cálculos."
        )
        return

    selected_module_id = st.selectbox(
        "Módulo FV",
        list(module_options),
        format_func=lambda key: _component_label(module_options[key]),
        key="solar-design-module",
    )
    module = module_options[selected_module_id]
    attributes = module.get("attributes", [])
    st.caption(
        "La selección de equipo no verifica sus atributos. Los parámetros con estado "
        "UNVERIFIED_CANDIDATE mantienen las ecuaciones en HOLD."
    )

    results = []
    derived_values: dict[str, Any] = {}
    for equation_id, label in _EQUATIONS:
        resolved, calculated = _run_equation(
            equation_id, design, attributes, derived_values=derived_values
        )
        if calculated and calculated["status"] == "PASS":
            if equation_id == "EQ-PV-002":
                derived_values["cell_temperature_c"] = {
                    "value": calculated["value"],
                    "unit": "°C",
                    "provenance": "CALCULATED_BY_EQ-PV-002",
                }
            if equation_id == "EQ-PV-006":
                calculated_outputs["pv_dc_power_estimate_w"] = {
                    "value": calculated["value"],
                    "unit": "W",
                    "provenance": "EQ-PV-006",
                    "component_id": selected_module_id,
                    "component_label": _component_label(module),
                }
                project["calculated_outputs"] = calculated_outputs
                st.session_state["ese_project"] = project
            results.append({
                "Ecuación": equation_id,
                "Cálculo": label,
                "Estado": "PASS",
                "Resultado": calculated["value"],
                "Unidad / salida": calculated["output"],
                "Datos faltantes": "—",
                "Datos sin verificar": "—",
            })
        else:
            results.append({
                "Ecuación": equation_id,
                "Cálculo": label,
                "Estado": "HOLD",
                "Resultado": None,
                "Unidad / salida": calculated["output"] if calculated else "—",
                "Datos faltantes": ", ".join(resolved.get("missing", [])) or "—",
                "Datos sin verificar": ", ".join(resolved.get("unverified", [])) or "—",
            })
    st.dataframe(results, use_container_width=True, hide_index=True)
    st.caption(
        "PASS indica que la ecuación se ejecutó con entradas resueltas y verificadas. "
        "No certifica por sí solo límites MPPT/OEM, protecciones, instalación ni cumplimiento normativo."
    )
