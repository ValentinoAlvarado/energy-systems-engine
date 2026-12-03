import re

import streamlit as st


_ATTRIBUTE_GROUPS = {
    "Parámetros eléctricos": [
        ("pv.maximum_power", "Potencia máxima (Pmax)", "W"),
        ("pv.maximum_power_voltage", "Tensión en máxima potencia (Vmp)", "V"),
        ("pv.maximum_power_current", "Corriente en máxima potencia (Imp)", "A"),
        ("pv.open_circuit_voltage", "Tensión de circuito abierto (Voc)", "V"),
        ("pv.short_circuit_current", "Corriente de cortocircuito (Isc)", "A"),
        ("pv.maximum_system_voltage", "Tensión máxima del sistema", "V"),
        ("pv.maximum_series_fuse", "Fusible máximo en serie", "A"),
        ("pv.power_tolerance", "Tolerancia de potencia", "%"),
        ("pv.cell_efficiency", "Eficiencia de célula", "%"),
    ],
    "Parámetros térmicos": [
        ("pv.isc_temperature_coefficient", "Coeficiente térmico de Isc", "1/K"),
        ("pv.voc_temperature_coefficient", "Coeficiente térmico de Voc", "1/K"),
        ("pv.pmax_temperature_coefficient", "Coeficiente térmico de Pmax", "1/K"),
        ("pv.noct", "NOCT / NMOT", "°C"),
    ],
    "Características físicas": [
        ("pv.dimensions", "Dimensiones del módulo", "mm"),
        ("pv.weight", "Masa del módulo", "kg"),
        ("pv.cell_technology", "Tecnología de célula", "—"),
        ("pv.cell_count", "Número de células", "cells"),
        ("pv.connector_type", "Tipo de conector", "—"),
        ("pv.fire_class", "Clase de resistencia al fuego", "—"),
    ],
}


def _format_value(value: object) -> str:
    if value is None:
        return "No detectado"
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def _safe_key(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-") or "document"


def render_attribute_candidates(
    result: dict,
    document_key: str | None = None,
) -> None:
    """Render extracted candidates as clearly labelled, read-only engineering fields."""
    candidates = result.get("attribute_candidates", [])
    key_prefix = _safe_key(document_key or result.get("stored_name", "document"))
    candidate_map: dict[str, list[dict]] = {}
    for candidate in candidates:
        candidate_map.setdefault(candidate["canonical_name"], []).append(candidate)

    diagnostics = result.get("extraction_diagnostics", {})
    extraction_status = result.get("extraction_status")

    st.subheader("2. Parámetros técnicos reconocidos")
    st.caption(
        "Los campos son de solo lectura. Los valores proceden del documento "
        "y permanecen como candidatos hasta su verificación."
    )

    if candidates:
        st.success(
            f"{len(candidates)} candidato(s) reconocidos · "
            f"{len(candidate_map)} atributo(s) distintos."
        )
        if result.get("selected_model"):
            st.caption(f"Modelo seleccionado: {result['selected_model']}")
    else:
        message = result.get(
            "extraction_message",
            "No se reconocieron atributos PV con las reglas disponibles.",
        )
        if extraction_status == "OCR_REQUIRED":
            st.warning(message)
        else:
            st.warning(message)
        if diagnostics:
            st.caption(
                f"Diagnóstico: {diagnostics.get('text_character_count', 0):,} "
                f"caracteres de texto · "
                f"{diagnostics.get('tables_detected', 0)} tablas detectadas · "
                f"{diagnostics.get('candidate_count', 0)} candidatos."
            )

    for group_index, (group_name, attributes) in enumerate(_ATTRIBUTE_GROUPS.items()):
        detected_count = sum(
            bool(candidate_map.get(canonical_name))
            for canonical_name, _, _ in attributes
        )
        with st.expander(
            f"{group_name} · {detected_count}/{len(attributes)} reconocidos",
            expanded=(group_index == 0 or bool(candidates)),
        ):
            for attribute_index, (canonical_name, label, expected_unit) in enumerate(attributes):
                matches = candidate_map.get(canonical_name, [])
                if not matches:
                    col1, col2, col3 = st.columns([3.4, 2.2, 1.1])
                    col1.text_input(
                        "Parámetro",
                        value=label,
                        disabled=True,
                        key=f"{key_prefix}-{canonical_name}-label",
                    )
                    col2.text_input(
                        "Valor extraído",
                        value="No detectado",
                        disabled=True,
                        key=f"{key_prefix}-{canonical_name}-missing",
                    )
                    col3.text_input(
                        "Unidad",
                        value=expected_unit,
                        disabled=True,
                        key=f"{key_prefix}-{canonical_name}-unit",
                    )
                    continue

                for match_index, candidate in enumerate(matches):
                    provenance = candidate.get("provenance", {})
                    col1, col2, col3 = st.columns([3.4, 2.2, 1.1])
                    col1.text_input(
                        "Parámetro",
                        value=label,
                        disabled=True,
                        key=(
                            f"{key_prefix}-{canonical_name}-{match_index}-label"
                        ),
                    )
                    col2.text_input(
                        "Valor extraído",
                        value=_format_value(candidate.get("value")),
                        disabled=True,
                        key=(
                            f"{key_prefix}-{canonical_name}-{match_index}-value"
                        ),
                    )
                    col3.text_input(
                        "Unidad",
                        value=candidate.get("unit") or expected_unit,
                        disabled=True,
                        key=(
                            f"{key_prefix}-{canonical_name}-{match_index}-unit"
                        ),
                    )
                    condition = candidate.get("reference_condition") or "Condición no identificada"
                    page = provenance.get("page_number")
                    section = provenance.get("section") or "Sección no identificada"
                    st.caption(
                        f"Estado: candidato sin verificar · "
                        f"Condición: {condition} · "
                        f"Origen: página {page if page is not None else '—'} · {section}"
                    )
                    with st.expander(
                        f"Ver evidencia documental · {label} · registro {match_index + 1}",
                        expanded=False,
                    ):
                        st.code(candidate.get("evidence_text") or "Sin evidencia textual")
                        st.json(provenance)
                if attribute_index < len(attributes) - 1:
                    st.divider()

    st.caption(
        "Un campo con «No detectado» no significa que el fabricante no publique "
        "ese parámetro; significa que el parser no lo identificó en este documento."
    )
