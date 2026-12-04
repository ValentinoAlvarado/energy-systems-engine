from __future__ import annotations

import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
repository_root_string = str(REPOSITORY_ROOT)
if repository_root_string not in sys.path:
    sys.path.insert(0, repository_root_string)

import streamlit as st

from apps.web.views.catalogs import (
    render_attribute_catalog_page,
    render_formula_page,
)
from apps.web.views.comparison import render_comparison_page
from apps.web.views.components import render_components_page
from apps.web.views.products import render_products_page
from energy_engine.catalog.registry import (
    get_attributes,
    get_component_types,
    get_formulas,
    validate_catalogs,
)


APP_BUILD_ID = "ESE-2026.12.04-EPEVER-CELL-GEOMETRY-02"

st.set_page_config(
    page_title="Energy Systems Engine",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .block-container {
        max-width: 1500px;
        padding-top: 1.25rem;
        padding-bottom: 2rem;
      }
      [data-testid="stSidebar"] {
        background: #f5f7fa;
        border-right: 1px solid #e4e8ee;
      }
      [data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #e6eaf0;
        border-radius: 8px;
        padding: 0.55rem 0.75rem;
      }
      [data-testid="stExpander"] {
        border-color: #e6eaf0;
        border-radius: 8px;
      }
      div.stButton > button, div.stDownloadButton > button {
        border-radius: 6px;
      }
      h1, h2, h3 {
        letter-spacing: -0.02em;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

SESSION_DEFAULTS = {
    "ingested_documents": {},
    "comparison_products": {},
    "external_components": {},
    "pv_requirements": {
        "minimum_pmax_w": None,
        "maximum_voc_v": None,
        "maximum_isc_a": None,
        "minimum_system_voltage_rating_v": None,
        "maximum_mass_kg": None,
    },
}
for state_key, default_value in SESSION_DEFAULTS.items():
    if state_key not in st.session_state:
        st.session_state[state_key] = default_value

page_options = [
    "Productos",
    "Componentes externos",
    "Atributos",
    "Fórmulas",
    "Comparación",
]

with st.sidebar:
    st.markdown("## ⚡ ESE")
    st.caption("Energy Systems Engine")
    selected_page = st.radio(
        "Módulos",
        page_options,
        label_visibility="collapsed",
    )
    st.divider()
    st.caption("Catálogo técnico")
    m1, m2 = st.columns(2)
    m1.metric("Componentes", len(get_component_types()))
    m2.metric("Atributos", len(get_attributes()))
    m3, m4 = st.columns(2)
    m3.metric("Fórmulas", len(get_formulas()))
    m4.metric("En sesión", len(st.session_state["external_components"]) + len(st.session_state["comparison_products"]))
    st.divider()
    st.caption(
        "Los catálogos se mantienen separados de los datos de cada proyecto. "
        "Los registros de esta versión viven en la sesión y pueden exportarse."
    )

header_left, header_right = st.columns([4, 1])
with header_left:
    st.title("Energy Systems Engine")
    st.caption("Selección técnica y económica de equipos y componentes energéticos")
    st.caption(
        f"Build {APP_BUILD_ID} · 37 tipos de componentes · "
        f"{len(get_attributes())} atributos · {len(get_formulas())} fórmulas"
    )
with header_right:
    st.markdown(
        f"<div style='text-align:right;padding-top:1.1rem;color:#667085;font-size:0.85rem'>"
        f"{selected_page}</div>",
        unsafe_allow_html=True,
    )

catalog_issues = validate_catalogs()
if catalog_issues:
    st.error(
        "El catálogo presenta referencias inconsistentes. "
        "No se deben utilizar las fórmulas afectadas hasta corregirlas."
    )
    with st.expander("Detalles de validación del catálogo"):
        for issue in catalog_issues:
            st.write(f"- {issue}")

if selected_page == "Productos":
    render_products_page(REPOSITORY_ROOT)
elif selected_page == "Componentes externos":
    render_components_page(REPOSITORY_ROOT)
elif selected_page == "Atributos":
    render_attribute_catalog_page()
elif selected_page == "Fórmulas":
    render_formula_page(REPOSITORY_ROOT)
elif selected_page == "Comparación":
    render_comparison_page()

st.divider()
st.caption(
    "ESE · Los valores extraídos o introducidos manualmente no se consideran "
    "verificados hasta contrastarlos con la fuente OEM o una medición trazable."
)
