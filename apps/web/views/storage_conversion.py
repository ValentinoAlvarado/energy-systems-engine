from __future__ import annotations

from typing import Any
import math

import streamlit as st

from energy_engine.physics.conversion.solar_converters import (
    evaluate_conversion_equation,
)
from energy_engine.physics.pv.variable_catalog import get_solar_variable, resolve_equation_inputs
from energy_engine.physics.storage.battery_equations import evaluate_battery_equation

_VERIFIED_STATES = {
    "VERIFIED_FROM_SOURCE",
    "OEM_VERIFIED",
    "VERIFIED_EXPERIMENTALLY",
    "MEASURED",
}


def _optional_float(raw: str) -> float | None:
    token = str(raw).strip()
    if not token:
        return None
    try:
        return float(token.replace(",", "."))
    except ValueError as exc:
        raise ValueError(f"Valor numérico inválido: {raw}") from exc


def _optional_positive_int(raw: str, label: str) -> int | None:
    token = str(raw).strip()
    if not token:
        return None
    try:
        value = int(token)
    except ValueError as exc:
        raise ValueError(f"{label}: introduce un entero positivo.") from exc
    if value < 1:
        raise ValueError(f"{label}: introduce un entero positivo.")
    return value


def _label(component: dict[str, Any]) -> str:
    return (
        f"{component.get('manufacturer') or 'Fabricante no indicado'} · "
        f"{component.get('model') or 'Modelo no indicado'} "
        f"[{component.get('category') or component.get('component_type_id') or 'Componente'}]"
    )


def _select_component(
    components: dict[str, dict[str, Any]],
    label: str,
    allowed_types: set[str],
    key: str,
    optional: bool = False,
) -> str | None:
    options = [
        component_id
        for component_id, item in components.items()
        if item.get("component_type_id") in allowed_types
    ]
    if not options:
        st.selectbox(label, ["Sin equipos compatibles"], disabled=True, key=f"{key}-empty")
        return None
    choices: list[str | None] = ([None] if optional else []) + options
    selected = st.selectbox(
        label,
        choices,
        format_func=lambda value: "No seleccionado" if value is None else _label(components[value]),
        key=key,
    )
    return selected


def _attrs(components: dict[str, dict[str, Any]], component_id: str | None) -> list[dict[str, Any]]:
    if component_id is None:
        return []
    component = components.get(component_id, {})
    identity_complete = bool(
        str(component.get("manufacturer") or "").strip()
        and str(component.get("model") or "").strip()
    )
    condition_required = {
        "capacity_ah",
        "conductor_resistivity_ohm_m",
        "conductor_temperature_coefficient_per_k",
        "conductor_resistivity_reference_temperature_c",
        "reactance_ohm_per_km",
        "depth_of_discharge_max_pct",
        "battery_charge_voltage_max_v",
        "mppt_battery_voltage_max_v",
        "battery_charge_current_max_a",
        "mppt_charge_current_max_a",
        "bms_peak_discharge_current_a",
        "bms_peak_duration_s",
        "mppt_efficiency_pct",
        "inverter_continuous_power_w",
        "inverter_efficiency_pct",
        "inverter_surge_power_w",
        "inverter_surge_efficiency_pct",
        "inverter_surge_duration_s",
    }
    validated = []
    for original in component.get("attributes", []):
        item = dict(original)
        name = item.get("name") or item.get("attribute_id")
        reasons = []
        if not identity_complete:
            reasons.append("El componente requiere fabricante y modelo/MPN exactos.")
        if name in condition_required and not str(item.get("condition") or "").strip():
            reasons.append("Falta condición OEM (régimen, punto operativo, temperatura, SOC o duración, según el parámetro).")
        if reasons:
            provenance = item.get("provenance")
            if not isinstance(provenance, dict):
                provenance = {"source_detail": provenance}
            provenance["calculation_gate"] = reasons
            item["provenance"] = provenance
            item["verification_status"] = "UNVERIFIED_CANDIDATE"
        validated.append(item)
    return validated


def _validate_attribute_units(attributes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep equation inputs on HOLD when the stored unit is not the catalog unit."""
    validated = []
    for original in attributes:
        item = dict(original)
        name = item.get("name") or item.get("attribute_id")
        definition = get_solar_variable(name) if name else None
        expected_unit = definition.get("unit") if definition else None
        observed_unit = item.get("unit")
        if expected_unit and observed_unit != expected_unit:
            provenance = item.get("provenance")
            if not isinstance(provenance, dict):
                provenance = {"source_detail": provenance}
            provenance["unit_validation"] = {
                "status": "HOLD",
                "expected_unit": expected_unit,
                "observed_unit": observed_unit,
            }
            item["provenance"] = provenance
            item["verification_status"] = "UNVERIFIED_CANDIDATE"
        validated.append(item)
    return validated


def _combine_limit_attributes(
    base_attributes: list[dict[str, Any]],
    additional_attributes: list[dict[str, Any]],
    names: tuple[str, ...],
) -> list[dict[str, Any]]:
    """Use the strictest verified limit when battery and BMS publish the same constraint."""
    merged: dict[str, dict[str, Any]] = {}
    for item in [*base_attributes, *additional_attributes]:
        name = item.get("name") or item.get("attribute_id")
        if name and name not in names:
            merged[name] = dict(item)

    for name in names:
        candidates = [
            item
            for item in [*base_attributes, *additional_attributes]
            if (item.get("name") or item.get("attribute_id")) == name
            and item.get("value") is not None
        ]
        verified = []
        invalid_verified = []
        unverified_candidates = []
        for item in candidates:
            if item.get("verification_status") not in _VERIFIED_STATES:
                unverified_candidates.append(item)
                continue
            try:
                numeric_value = float(item["value"])
                if not math.isfinite(numeric_value):
                    raise ValueError("non-finite value")
            except (KeyError, TypeError, ValueError):
                invalid_verified.append(item)
                continue
            verified.append((numeric_value, item))

        if invalid_verified:
            # A verified but malformed limit must block the equation, not be silently ignored.
            merged[name] = dict(invalid_verified[-1])
        elif unverified_candidates:
            # A second selected safety limit that is still a candidate also blocks PASS.
            merged[name] = dict(unverified_candidates[-1])
        elif verified:
            limiting_value, limiting = min(verified, key=lambda pair: pair[0])
            merged[name] = {
                "name": name,
                "value": limiting_value,
                "unit": limiting.get("unit"),
                "verification_status": limiting.get("verification_status"),
                "condition": limiting.get("condition"),
                "provenance": {
                    "aggregation": "MINIMUM_OF_VERIFIED_BATTERY_AND_BMS_LIMITS",
                    "sources": [
                        {
                            "value": value,
                            "unit": item.get("unit"),
                            "verification_status": item.get("verification_status"),
                            "condition": item.get("condition"),
                            "provenance": item.get("provenance"),
                        }
                        for value, item in verified
                    ],
                },
            }
        elif candidates:
            # Keep an unverified candidate visible so the resolver returns HOLD rather than hiding it.
            merged[name] = dict(candidates[-1])
    return list(merged.values())


def _run(
    equation_id: str,
    evaluator: Any,
    attributes: list[dict[str, Any]],
    *,
    design: dict[str, Any] | None = None,
    measurements: dict[str, Any] | None = None,
    derived: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    resolved = resolve_equation_inputs(
        equation_id,
        design_inputs=design or {},
        component_attributes=attributes,
        site_conditions=design or {},
        measurements=measurements or {},
        derived_values=derived or {},
        scenario_values=design or {},
    )
    if resolved.get("status") != "READY":
        return resolved, None
    values = {
        name: item["value"]
        for name, item in resolved.get("inputs", {}).items()
    }
    try:
        calculated = evaluator(equation_id, values)
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        return {
            "status": "HOLD",
            "missing": [],
            "unverified": [],
            "error": f"{type(exc).__name__}: {exc}",
        }, None
    return resolved, calculated


def _result_row(
    equation_id: str,
    title: str,
    resolved: dict[str, Any],
    calculated: dict[str, Any] | None,
) -> dict[str, Any]:
    status = calculated.get("status") if calculated else resolved.get("status", "HOLD")
    return {
        "Ecuación": equation_id,
        "Cálculo": title,
        "Estado": status,
        "Resultado": calculated.get("value") if calculated else None,
        "Unidad / salida": calculated.get("output") if calculated else "—",
        "Datos faltantes": ", ".join(resolved.get("missing", [])) or "—",
        "Datos sin verificar": ", ".join(resolved.get("unverified", [])) or "—",
        "Detalle": resolved.get("error") or "—",
    }


def render_storage_conversion_page() -> None:
    st.header("Almacenamiento BESS y conversión DC/AC")
    st.caption(
        "Cálculos integrados de batería, MPPT, inversor y coordinación BMS. "
        "Los datos OEM solo se usan cuando corresponden al equipo seleccionado y están verificados."
    )

    project = st.session_state.setdefault("ese_project", {})
    inputs = project.setdefault("storage_conversion_inputs", {})
    components = st.session_state.get("ese_components", {})

    st.subheader("1. Equipos del proyecto")
    st.caption(
        "Selecciona los equipos reales registrados en el catálogo. Si un parámetro está en el BMS "
        "integrado de la batería, puede mantenerse en el registro de batería; el BMS separado es opcional."
    )
    c1, c2 = st.columns(2)
    battery_id = _select_component(
        components, "Batería / rack", {"battery", "battery_rack"}, "bess-battery"
    )
    bms_id = _select_component(
        components, "BMS independiente (opcional)", {"bms", "battery"}, "bess-bms", optional=True
    )
    mppt_id = _select_component(
        components, "Controlador MPPT", {"mppt_controller", "hybrid_inverter"}, "bess-mppt"
    )
    inverter_id = _select_component(
        components, "Inversor", {"inverter", "hybrid_inverter"}, "bess-inverter"
    )

    st.subheader("2. Decisiones del diseñador y condiciones de medición")
    with st.form("bess-conversion-design-inputs"):
        c1, c2, c3 = st.columns(3)
        series_raw = c1.text_input(
            "Módulos de batería en serie",
            value="" if inputs.get("battery_modules_series_count") is None else str(inputs["battery_modules_series_count"]),
        )
        parallel_raw = c2.text_input(
            "Strings de batería en paralelo",
            value="" if inputs.get("battery_strings_parallel_count") is None else str(inputs["battery_strings_parallel_count"]),
        )
        dod_raw = c3.text_input(
            "DoD seleccionada (%)",
            value="" if inputs.get("depth_of_discharge_pct") is None else str(inputs["depth_of_discharge_pct"]),
        )
        c4, c5, c6 = st.columns(3)
        soh_raw = c4.text_input(
            "SOH medido/informado por BMS (%)",
            value="" if inputs.get("state_of_health_pct") is None else str(inputs["state_of_health_pct"]),
        )
        load_raw = c5.text_input(
            "Potencia AC de carga del escenario (W)",
            value="" if inputs.get("ac_load_power_w") is None else str(inputs["ac_load_power_w"]),
        )
        charge_voltage_raw = c6.text_input(
            "Tensión objetivo de carga (V)",
            value="" if inputs.get("battery_charge_voltage_target_v") is None else str(inputs["battery_charge_voltage_target_v"]),
        )
        soh_evidence = st.text_input(
            "Fuente / método / fecha de SOH",
            value=inputs.get("state_of_health_evidence", ""),
            help="Identifica la lectura del BMS o el ensayo y su fecha. No se supone SOH = 100 %.",
        )
        save = st.form_submit_button("Guardar variables de diseño y medición", type="primary")

    if save:
        try:
            updates = {
                "battery_modules_series_count": _optional_positive_int(series_raw, "Módulos en serie"),
                "battery_strings_parallel_count": _optional_positive_int(parallel_raw, "Strings en paralelo"),
                "depth_of_discharge_pct": _optional_float(dod_raw),
                "state_of_health_pct": _optional_float(soh_raw),
                "ac_load_power_w": _optional_float(load_raw),
                "battery_charge_voltage_target_v": _optional_float(charge_voltage_raw),
                "state_of_health_evidence": soh_evidence.strip(),
            }
            for key in ("depth_of_discharge_pct", "state_of_health_pct"):
                if updates[key] is not None and not 0 <= updates[key] <= 100:
                    raise ValueError(f"{key} debe estar entre 0 y 100 %.")
            for key in ("ac_load_power_w", "battery_charge_voltage_target_v"):
                if updates[key] is not None and updates[key] <= 0:
                    raise ValueError(f"{key} debe ser mayor que cero.")
            if updates["state_of_health_pct"] is not None and not updates["state_of_health_evidence"]:
                raise ValueError("Añade la fuente/método/fecha del SOH medido.")
            inputs.update(updates)
            project["storage_conversion_inputs"] = inputs
            st.session_state["ese_project"] = project
            st.success("Variables de diseño y medición guardadas en el proyecto.")
        except ValueError as exc:
            st.error(str(exc))

    battery_attributes = _validate_attribute_units(_attrs(components, battery_id))
    bms_attributes = _validate_attribute_units(_attrs(components, bms_id))
    mppt_attributes = _validate_attribute_units(_attrs(components, mppt_id))
    inverter_attributes = _validate_attribute_units(_attrs(components, inverter_id))

    battery_and_bms = _combine_limit_attributes(
        battery_attributes,
        bms_attributes,
        (
            "depth_of_discharge_max_pct",
            "battery_charge_voltage_max_v",
            "battery_charge_current_max_a",
            "bms_peak_discharge_current_a",
            "bms_peak_duration_s",
        ),
    )
    mppt_and_battery = _combine_limit_attributes(
        mppt_attributes,
        battery_and_bms,
        (
            "mppt_battery_voltage_max_v",
            "battery_charge_voltage_max_v",
            "mppt_charge_current_max_a",
            "battery_charge_current_max_a",
        ),
    )
    inverter_and_bms = _combine_limit_attributes(
        inverter_attributes,
        battery_and_bms,
        (
            "bms_peak_discharge_current_a",
            "bms_peak_duration_s",
            "inverter_surge_duration_s",
        ),
    )

    st.subheader("3. Resultados del modelo y compatibilidad")
    pv_output = project.get("calculated_outputs", {}).get("pv_dc_power_estimate_w")
    if pv_output and pv_output.get("value") is not None:
        st.metric("Potencia DC FV transferida desde Configuración FV", f"{float(pv_output['value']):,.3f} W")
        st.caption(
            "Origen: EQ-PV-006 · módulo FV: "
            + str(pv_output.get("component_label") or pv_output.get("component_id") or "no indicado")
        )
        pv_derived = {
            "pv_dc_power_estimate_w": {
                "value": pv_output["value"],
                "unit": "W",
                "provenance": pv_output.get("provenance", "EQ-PV-006"),
            }
        }
    else:
        pv_derived = {}
        st.warning(
            "No hay una salida FV vigente de EQ-PV-006. Completa Configuración FV con un módulo "
            "y parámetros OEM verificados; no se acepta una potencia FV manual como sustituto."
        )

    design = {
        key: inputs.get(key)
        for key in (
            "battery_modules_series_count",
            "battery_strings_parallel_count",
            "depth_of_discharge_pct",
            "ac_load_power_w",
            "battery_charge_voltage_target_v",
        )
    }
    measurements = {}
    if inputs.get("state_of_health_pct") is not None:
        measurements["state_of_health_pct"] = {
            "value": inputs["state_of_health_pct"],
            "unit": "%",
            "provenance": inputs.get("state_of_health_evidence"),
        }

    results: list[dict[str, Any]] = []
    derived: dict[str, Any] = dict(pv_derived)

    # Battery module nominal energy and bank topology.
    resolved, calc = _run(
        "EQ-BAT-001", evaluate_battery_equation, battery_attributes, design=design
    )
    results.append(_result_row("EQ-BAT-001", "Energía nominal del módulo de batería", resolved, calc))
    if calc and calc.get("status") == "PASS":
        derived["nominal_energy_kwh"] = {
            "value": calc["value"], "unit": "kWh", "provenance": "EQ-BAT-001"
        }

    resolved, calc = _run(
        "EQ-BAT-003", evaluate_battery_equation, battery_attributes, design=design
    )
    results.append(_result_row("EQ-BAT-003", "Energía nominal del banco serie/paralelo", resolved, calc))
    if calc and calc.get("status") == "PASS":
        derived["nominal_energy_kwh"] = {
            "value": calc["value"], "unit": "kWh", "provenance": "EQ-BAT-003"
        }
        derived["battery_bank_nominal_energy_kwh"] = derived["nominal_energy_kwh"]

    resolved, calc = _run(
        "EQ-BAT-002",
        evaluate_battery_equation,
        battery_and_bms,
        design=design,
        measurements=measurements,
        derived=derived,
    )
    results.append(_result_row("EQ-BAT-002", "Energía utilizable limitada por DoD y SOH", resolved, calc))
    if calc and calc.get("status") == "PASS":
        derived["usable_energy_kwh"] = {
            "value": calc["value"], "unit": "kWh", "provenance": "EQ-BAT-002"
        }

    resolved, calc = _run(
        "EQ-BAT-004",
        evaluate_battery_equation,
        inverter_attributes,
        design=design,
        derived=derived,
    )
    results.append(_result_row("EQ-BAT-004", "Autonomía aproximada para carga AC constante", resolved, calc))

    # MPPT charging current and OEM current limits.
    resolved, calc = _run(
        "EQ-MPPT-001",
        evaluate_conversion_equation,
        mppt_and_battery,
        design=design,
        derived=derived,
    )
    results.append(_result_row("EQ-MPPT-001", "Corriente de carga calculada del MPPT", resolved, calc))
    if calc and calc.get("status") == "PASS":
        derived["mppt_battery_charge_current_a"] = {
            "value": calc["value"], "unit": "A", "provenance": "EQ-MPPT-001"
        }

    resolved, calc = _run(
        "EQ-MPPT-002",
        evaluate_conversion_equation,
        mppt_and_battery,
        derived=derived,
    )
    results.append(_result_row("EQ-MPPT-002", "Límite de corriente MPPT frente a batería/BMS", resolved, calc))

    # Inverter DC continuous and surge current; then BMS current/time coordination.
    resolved, calc = _run(
        "EQ-INV-001", evaluate_conversion_equation, inverter_attributes, design=design
    )
    results.append(_result_row("EQ-INV-001", "Corriente DC continua del inversor", resolved, calc))

    resolved, calc = _run(
        "EQ-INV-002", evaluate_conversion_equation, inverter_attributes, design=design
    )
    results.append(_result_row("EQ-INV-002", "Corriente DC pico del inversor", resolved, calc))
    if calc and calc.get("status") == "PASS":
        derived["inverter_dc_current_surge_a"] = {
            "value": calc["value"], "unit": "A", "provenance": "EQ-INV-002"
        }

    resolved, calc = _run(
        "EQ-INV-003",
        evaluate_conversion_equation,
        inverter_and_bms,
        design=design,
        derived=derived,
    )
    results.append(_result_row("EQ-INV-003", "Coordinación de corriente y duración de surge con BMS", resolved, calc))

    st.dataframe(results, use_container_width=True, hide_index=True)
    st.caption(
        "PASS solo confirma la ecuación o comparación indicada con datos resueltos. "
        "No certifica dimensionamiento de conductores, protecciones, autonomía dinámica, "
        "ventanas completas de tensión ni cumplimiento normativo."
    )

    with st.expander("Auditoría de atributos OEM utilizados", expanded=False):
        for role, component_id, attributes in (
            ("Batería", battery_id, battery_attributes),
            ("BMS", bms_id, bms_attributes),
            ("MPPT", mppt_id, mppt_attributes),
            ("Inversor", inverter_id, inverter_attributes),
        ):
            st.markdown(f"**{role}:** {(_label(components[component_id]) if component_id else 'No seleccionado')}")
            st.dataframe(
                [
                    {
                        "Atributo": item.get("name") or item.get("attribute_id"),
                        "Valor": item.get("value"),
                        "Unidad": item.get("unit"),
                        "Condición": item.get("condition"),
                        "Verificación": item.get("verification_status", "UNVERIFIED_CANDIDATE"),
                        "Fuente": (item.get("provenance") or {}).get("source"),
                        "Revisión": (item.get("provenance") or {}).get("revision"),
                        "Página/sección": (item.get("provenance") or {}).get("page_or_section"),
                    }
                    for item in attributes
                ],
                use_container_width=True,
                hide_index=True,
            )
