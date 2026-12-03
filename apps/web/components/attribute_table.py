import streamlit as st

from energy_engine.catalog.registry import get_attribute


def _display_value(candidate: dict) -> str:
    value = candidate.get("value")
    if value is None:
        return "—"
    if candidate.get("canonical_name") == "pv.power_tolerance":
        if "±" in str(candidate.get("original_value", "")):
            return f"±{abs(float(value)):g}"
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def render_attribute_candidates(
    result: dict,
    document_key: str | None = None,
) -> None:
    """Compact read-only datasheet sheet with evidence available on demand."""
    candidates = result.get("attribute_candidates", [])
    st.subheader("Atributos extraídos")
    if not candidates:
        st.info(result.get("extraction_message", "No se identificaron atributos."))
        return

    rows: list[dict] = []
    for index, candidate in enumerate(candidates):
        definition = get_attribute(candidate.get("canonical_name", ""))
        provenance = candidate.get("provenance", {})
        label = definition.get("label") if definition else candidate.get(
            "canonical_name", "Atributo"
        )
        page = provenance.get("page_number")
        rows.append(
            {
                "Parámetro": label,
                "Valor": _display_value(candidate),
                "Unidad": candidate.get("unit") or (definition or {}).get("unit", "—"),
                "Condición": candidate.get("reference_condition") or "No indicada",
                "Página": page if page is not None else "—",
                "Estado": "Sin verificar",
            }
        )

    st.dataframe(
        rows,
        use_container_width=True,
        hide_index=True,
        height=min(420, 38 * (len(rows) + 1)),
    )
    candidate_labels = [
        f"{row['Parámetro']} · {row['Valor']} {row['Unidad']} · pág. {row['Página']}"
        for row in rows
    ]
    selected_index = st.selectbox(
        "Consultar evidencia de un atributo",
        range(len(candidates)),
        format_func=lambda index: candidate_labels[index],
        key=f"{document_key or result.get('file_name', 'datasheet')}-evidence-select",
    )
    selected = candidates[selected_index]
    provenance = selected.get("provenance", {})
    st.caption(selected.get("evidence_text") or "No se conservó texto de evidencia.")
    with st.expander("Detalles de trazabilidad", expanded=False):
        st.json(provenance)

    st.caption(
        f"{len(candidates)} valores extraídos. Todos son candidatos documentales "
        "hasta completar su verificación con la fuente OEM."
    )
