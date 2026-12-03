from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from energy_engine.catalog.registry import (
    get_attributes,
    get_component_attributes,
    get_component_types,
    get_formulas,
)


def render_attribute_catalog_page() -> None:
    st.header("Atributos")
    st.caption(
        "Diccionario universal de magnitudes, unidades, dimensiones y relaciones "
        "con fórmulas. El mismo atributo canónico se reutiliza entre componentes."
    )

    attributes = get_attributes()
    component_types = get_component_types()
    q1, q2 = st.columns([1.4, 1])
    search = q1.text_input("Buscar atributo", placeholder="Ej. tensión, eficiencia, corriente")
    component_labels = {"Todos": None} | {
        item["label"]: item["id"] for item in component_types
    }
    selected_component = q2.selectbox(
        "Componente",
        list(component_labels),
    )

    relevant_ids = None
    if component_labels[selected_component]:
        relevant_ids = {
            item["id"]
            for item in get_component_attributes(component_labels[selected_component])
        }

    query = search.strip().casefold()
    rows = []
    for attribute in attributes:
        if relevant_ids is not None and attribute["id"] not in relevant_ids:
            continue
        haystack = " ".join(
            [
                attribute.get("id", ""),
                attribute.get("label", ""),
                attribute.get("description", ""),
                attribute.get("unit", ""),
                attribute.get("dimension", ""),
            ]
        ).casefold()
        if query and query not in haystack:
            continue
        rows.append(
            {
                "Atributo": attribute["label"],
                "ID canónico": attribute["id"],
                "Unidad": attribute.get("unit"),
                "Dimensión": attribute.get("dimension"),
                "Tipo": attribute.get("value_type"),
                "Fórmulas": ", ".join(attribute.get("formula_refs", [])) or "—",
            }
        )

    st.metric("Atributos en el diccionario", len(attributes))
    st.dataframe(
        rows,
        use_container_width=True,
        hide_index=True,
        height=560,
    )

    selected_attribute_label = st.selectbox(
        "Ver definición",
        ["—"] + [item["label"] for item in attributes],
    )
    if selected_attribute_label != "—":
        selected = next(
            item for item in attributes
            if item["label"] == selected_attribute_label
        )
        st.markdown(
            f"**{selected['id']}** · {selected['unit']} · {selected['dimension']}"
        )
        st.write(selected["description"])
        if selected.get("formula_refs"):
            st.caption("Fórmulas relacionadas: " + " · ".join(selected["formula_refs"]))


def render_formula_page(repository_root: Path) -> None:
    st.header("Fórmulas")
    st.caption(
        "Biblioteca de cálculo para selección y evaluación de equipos. "
        "Cada ecuación declara sus entradas, salida, componentes y supuestos."
    )

    formulas = get_formulas()
    formula_labels = {
        f"{item['id']} · {item['title']}": item for item in formulas
    }
    selected_label = st.selectbox(
        "Consultar fórmula",
        list(formula_labels),
    )
    selected = formula_labels[selected_label]

    st.markdown(f"### {selected['title']}")
    st.caption(f"{selected['id']} · {selected['domain']}")
    st.latex(selected["equation"])

    attributes_by_id = {item["id"]: item for item in get_attributes()}
    input_rows = [
        {
            "Atributo": attributes_by_id[item]["label"],
            "ID": item,
            "Unidad": attributes_by_id[item]["unit"],
            "Descripción": attributes_by_id[item]["description"],
        }
        for item in selected.get("inputs", [])
        if item in attributes_by_id
    ]
    st.markdown("**Datos requeridos**")
    st.dataframe(input_rows, use_container_width=True, hide_index=True)

    output = attributes_by_id.get(selected.get("output"), {})
    st.markdown(
        f"**Resultado:** {output.get('label', selected.get('output'))} "
        f"({output.get('unit', '—')})"
    )
    st.markdown(
        "**Componentes relacionados:** "
        + " · ".join(selected.get("components", []))
    )
    st.markdown("**Supuestos y límites de uso**")
    for assumption in selected.get("assumptions", []):
        st.markdown(f"- {assumption}")
    if selected.get("notes"):
        st.info(selected["notes"])

    formula_path = repository_root / "docs" / "formula-library.md"
    with st.expander("Abrir biblioteca completa en Markdown", expanded=False):
        if formula_path.is_file():
            st.markdown(
                formula_path.read_text(encoding="utf-8"),
                unsafe_allow_html=False,
            )
        else:
            st.error("No se encontró docs/formula-library.md en el despliegue.")

    with st.expander("Ver registro estructurado de la fórmula", expanded=False):
        st.json(selected)
