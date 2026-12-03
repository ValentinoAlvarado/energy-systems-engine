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
        ("pv.maximum_series_fuse", "Fusible indicado en la ficha", "A"),
        ("pv.power_tolerance", "Tolerancia de potencia", "%"),
        ("pv.cell_efficiency", "Eficiencia de célula", "%"),
    ],
    "Parámetros térmicos": [
        ("pv.isc_temperature_coefficient", "Coeficiente térmico de Isc", "1/K"),
        ("pv.voc_temperature_coefficient", "Coeficiente térmico de Voc", "1/K"),
        ("pv.pmax_temperature_coefficient", "Coeficiente térmico de Pmax", "1/K"),
        ("pv.noct", "NOCT / NMOT", "°C"),
    ],
    "Características físicas y constructivas": [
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
    """Show extracted datasheet attributes in labelled, read-only fields."""
    candidates = result.get("attribute_candidates", [])
    key_prefix = _safe_key(document_key or result.get("stored_name", "document"))
    candidate_map: dict[str, list[dict]] = {}
    for candidate in candidates:
        candidate_map.setdefault(candidate["canonical_name"], []).append(candidate)

    diagnostics = result.get("extraction_diagnostics", {})
    st.subheader("2. Parámetros técnicos")
    st.caption(
        "Los valores se muestran en campos de solo lectura. La extracción "
        "conserva la evidencia y no certifica por sí sola los datos del fabricante."
    )

    if candidates:
        st.success(
            f"{len(candidates)} valores candidatos · "
            f"{len(candidate_map)} parámetros identificados."
        )
        if result.get("selected_model"):
            st.markdown(f"**Variante analizada:** {result['selected_model']}")
    else:
        st.warning(
            result.get(
                "extraction_message",
                "No se reconocieron atributos PV con las reglas actuales.",
            )
        )
        if diagnostics:
            st.caption(
                f"{diagnostics.get('text_character_count', 0):,} caracteres "
                f"· {diagnostics.get('tables_detected', 0)} tablas "
                f"· {diagnostics.get('images_detected', 0)} imágenes."
            )

    for group_index, (group_name, attributes) in enumerate(_ATTRIBUTE_GROUPS.items()):
        detected_count = sum(
            bool(candidate_map.get(canonical_name))
            for canonical_name, _, _ in attributes
        )
        with st.expander(
            f"{group_name}  ({detected_count}/{len(attributes)})",
            expanded=(group_index == 0),
        ):
            header_label, header_value, header_unit = st.columns([2.8, 1.7, 0.7])
            header_label.markdown("**Parámetro**")
            header_value.markdown("**Valor extraído**")
            header_unit.markdown("**Unidad**")
            st.divider()

            for canonical_name, label, expected_unit in attributes:
                matches = candidate_map.get(canonical_name, [])
                if not matches:
                    label_col, value_col, unit_col = st.columns([2.8, 1.7, 0.7])
                    label_col.markdown(f"_{label}_")
                    value_col.text_input(
                        "Valor no detectado",
                        value="No detectado",
                        disabled=True,
                        label_visibility="collapsed",
                        key=f"{key_prefix}-{canonical_name}-missing",
                    )
                    unit_col.markdown(f"{expected_unit}")
                    st.divider()
                    continue

                for match_index, candidate in enumerate(matches):
                    provenance = candidate.get("provenance", {})
                    label_col, value_col, unit_col = st.columns([2.8, 1.7, 0.7])
                    label_col.markdown(f"**{label}**")
                    value_col.text_input(
                        "Valor extraído",
                        value=_format_value(candidate.get("value")),
                        disabled=True,
                        label_visibility="collapsed",
                        key=(
                            f"{key_prefix}-{canonical_name}-{match_index}-value"
                        ),
                    )
                    displayed_unit = candidate.get("unit") or expected_unit
                    unit_col.markdown(f"{displayed_unit}")

                    condition = (
                        candidate.get("reference_condition")
                        or "Condición no identificada"
                    )
                    page = provenance.get("page_number")
                    details = (
                        f"Candidato sin verificar · {condition} · "
                        f"página {page if page is not None else '—'}"
                    )
                    st.caption(details)

                    unit_basis = candidate.get("unit_basis")
                    if unit_basis == "canonical_attribute_definition":
                        st.caption(
                            "La unidad normalizada procede del diccionario "
                            "del parámetro; no está impresa junto al valor."
                        )

                    with st.expander(
                        f"Evidencia del datasheet · {label} · registro {match_index + 1}",
                        expanded=False,
                    ):
                        st.code(
                            candidate.get("evidence_text") or "Sin evidencia textual"
                        )
                        st.json(provenance)
                    st.divider()

    st.caption(
        "«No detectado» significa que el parser no identificó el parámetro en "
        "este documento; no demuestra que el fabricante no lo publique."
    )
