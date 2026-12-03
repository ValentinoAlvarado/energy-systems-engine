import streamlit as st


_ATTRIBUTE_LABELS = {
    "pv.maximum_power": "Potencia máxima (Pmax)",
    "pv.maximum_power_current": "Corriente en máxima potencia (Imp)",
    "pv.maximum_power_voltage": "Tensión en máxima potencia (Vmp)",
    "pv.short_circuit_current": "Corriente de cortocircuito (Isc)",
    "pv.open_circuit_voltage": "Tensión de circuito abierto (Voc)",
    "pv.power_tolerance": "Tolerancia de potencia",
    "pv.maximum_system_voltage": "Tensión máxima del sistema",
    "pv.maximum_series_fuse": "Fusible máximo en serie",
    "pv.weight": "Masa del módulo",
    "pv.dimensions": "Dimensiones",
    "pv.cell_technology": "Tecnología de célula",
    "pv.fire_class": "Clase de resistencia al fuego",
    "pv.cell_count": "Número de células",
    "pv.connector_type": "Tipo de conector",
    "pv.cell_efficiency": "Eficiencia de célula",
    "pv.isc_temperature_coefficient": "Coeficiente térmico de Isc",
    "pv.voc_temperature_coefficient": "Coeficiente térmico de Voc",
    "pv.pmax_temperature_coefficient": "Coeficiente térmico de Pmax",
    "pv.noct": "Temperatura nominal de operación",
}


def render_attribute_candidates(result: dict, document_key: str) -> None:
    candidates = result.get("attribute_candidates", [])
    st.markdown("### Atributos extraídos")

    if not candidates:
        if result.get("available_models") and not result.get("selected_model"):
            st.warning(
                "La ficha contiene varios modelos. Selecciona el modelo exacto "
                "antes de extraer valores; no se asignarán columnas por suposición."
            )
        else:
            st.info(
                "No hay candidatos reconocidos con las reglas disponibles. "
                "Esto no demuestra que el datasheet carezca de esos parámetros."
            )
        return

    st.caption(
        "Campos prellenados desde el documento. Son candidatos documentales "
        "sin verificación independiente."
    )

    groups = {
        "Características eléctricas": [
            "pv.maximum_power",
            "pv.maximum_power_voltage",
            "pv.maximum_power_current",
            "pv.open_circuit_voltage",
            "pv.short_circuit_current",
            "pv.maximum_system_voltage",
            "pv.maximum_series_fuse",
            "pv.power_tolerance",
            "pv.cell_efficiency",
        ],
        "Características térmicas": [
            "pv.isc_temperature_coefficient",
            "pv.voc_temperature_coefficient",
            "pv.pmax_temperature_coefficient",
            "pv.noct",
        ],
        "Características físicas y constructivas": [
            "pv.dimensions",
            "pv.weight",
            "pv.cell_technology",
            "pv.cell_count",
            "pv.connector_type",
            "pv.fire_class",
        ],
    }

    for group_name, canonical_names in groups.items():
        group_candidates = [
            (index, candidate)
            for index, candidate in enumerate(candidates)
            if candidate["canonical_name"] in canonical_names
        ]
        if not group_candidates:
            continue

        with st.expander(f"{group_name} ({len(group_candidates)})", expanded=True):
            for index, candidate in group_candidates:
                label = _ATTRIBUTE_LABELS.get(
                    candidate["canonical_name"],
                    candidate["canonical_name"],
                )
                provenance = candidate["provenance"]
                col1, col2, col3 = st.columns([3, 2, 1])
                col1.text_input(
                    "Parámetro",
                    value=label,
                    disabled=True,
                    key=f"{document_key}-{index}-label",
                )
                col2.text_input(
                    "Valor extraído",
                    value=str(candidate["value"]),
                    disabled=True,
                    key=f"{document_key}-{index}-value",
                )
                col3.text_input(
                    "Unidad",
                    value=candidate.get("unit") or "No indicada",
                    disabled=True,
                    key=f"{document_key}-{index}-unit",
                )
                reference = (
                    f"Modelo: {candidate.get('component_model') or 'No asignado'} · "
                    f"Condición: {candidate.get('reference_condition') or 'No identificada'} · "
                    f"Origen: {provenance.get('source_file')} · "
                    f"Página: {provenance.get('page_number') or 'No paginada'}"
                )
                st.caption(reference)
                if candidate.get("unit_basis") == "explicit_row_label_unit":
                    st.caption("La unidad está declarada en la etiqueta de la fila.")
                elif candidate.get("unit_basis") == "canonical_attribute_definition":
                    st.caption("La unidad procede del diccionario canónico; no aparece impresa en la celda ni en la etiqueta.")
                with st.expander("Ver evidencia y coordenadas de origen"):
                    st.code(candidate["evidence_text"])
                    st.json(provenance)
                st.divider()
