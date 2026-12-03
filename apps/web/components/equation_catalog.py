import json
from pathlib import Path

import streamlit as st


def load_equation_catalog(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def render_equation_catalog(path: Path) -> None:
    catalog = load_equation_catalog(path)
    equations = [
        equation
        for domain in catalog["domains"]
        for equation in domain["equations"]
    ]

    st.header("Catálogo de modelos matemáticos")
    st.caption(catalog["scope"])
    metrics = st.columns(3)
    metrics[0].metric("Dominios físicos", len(catalog["domains"]))
    metrics[1].metric("Ecuaciones catalogadas", len(equations))
    metrics[2].metric(
        "Funciones implementadas o parciales",
        sum(item["status"] in {"implemented", "partial"} for item in equations),
    )

    status_labels = {
        "implemented": "Función implementada",
        "partial": "Implementación parcial",
        "catalogued": "Catalogada; pendiente de implementación",
        "virtual": "Modelo virtual / no disponible en hardware",
    }

    for domain in catalog["domains"]:
        with st.expander(
            f"{domain['name']} · {len(domain['equations'])} ecuaciones",
            expanded=True,
        ):
            st.write(domain["description"])
            for equation in domain["equations"]:
                st.markdown(f"**{equation['id']} — {equation['name']}**")
                st.latex(equation["latex"])
                st.caption(status_labels.get(equation["status"], equation["status"]))
                st.write(equation["implementation"])

                variables = equation.get("variables", [])
                if variables:
                    st.markdown("**Variables y magnitudes**")
                    st.dataframe(
                        variables,
                        use_container_width=True,
                        hide_index=True,
                    )

                left, right = st.columns(2)
                left.markdown("**Parámetros requeridos**")
                left.write(", ".join(equation.get("parameters", [])) or "Ninguno declarado")
                right.markdown("**Instrumentación / mediciones**")
                right.write(equation.get("measurements", []))

                assumptions = equation.get("assumptions", [])
                if assumptions:
                    with st.expander("Supuestos del modelo"):
                        for assumption in assumptions:
                            st.write(f"- {assumption}")
                st.divider()
