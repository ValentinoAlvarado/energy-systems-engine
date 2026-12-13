from __future__ import annotations

import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
repository_root_string = str(REPOSITORY_ROOT)
if repository_root_string not in sys.path:
    sys.path.insert(0, repository_root_string)

import streamlit as st

from apps.web.views.catalogs import render_attribute_catalog_page, render_formula_page
from apps.web.views.comparison import render_comparison_page
from apps.web.views.conductor_design import render_conductor_design_page
from apps.web.views.inverse_design import render_inverse_design_page
from apps.web.views.products import render_products_page
from apps.web.views.pv_design import render_pv_design_page
from apps.web.views.storage_conversion import render_storage_conversion_page
from apps.web.views.universal_workspace import (
    render_architecture_page,
    render_audit_page,
    render_compatibility_page,
    render_documents_page,
    render_project_page,
    render_requirements_page,
    render_universal_catalog_page,
)
from energy_engine.catalog.registry import (
    get_attributes,
    get_component_types,
    get_formulas,
    validate_catalogs,
)

APP_BUILD_ID = "ESE-SOLAR-ENGINE-2.0-INTEGRATED-WORKSPACE"

st.set_page_config(
    page_title="Solar Energy Systems Engine",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .block-container { max-width: 1540px; padding-top: 1.2rem; padding-bottom: 2rem; }
      [data-testid="stSidebar"] { border-right: 1px solid rgba(128,128,128,.22); }
      [data-testid="stMetric"] { border: 1px solid rgba(128,128,128,.24); border-radius: 9px; padding: .55rem .75rem; }
      [data-testid="stExpander"] { border-radius: 8px; }
      div.stButton > button, div.stDownloadButton > button { border-radius: 7px; }
    </style>
    """,
    unsafe_allow_html=True,
)

SESSION_DEFAULTS = {
    "ese_components": {},
    "ese_connections": [],
    "ese_requirements": [],
    "ese_documents": {},
    "ingested_documents": {},
    "comparison_products": {},
    "external_components": {},
    "ese_project": {
        "project_id": "default-project",
        "name": "Nuevo sistema energético",
        "description": "",
        "topology": "",
        "country": "",
    },
}
for key, value in SESSION_DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value

ADVANCED_PAGE_OPTIONS = [
    "Proyecto solar",
    "Configuración FV",
    "Almacenamiento y conversión",
    "Conductores · caída de tensión",
    "Catálogo de componentes",
    "Documentación solar",
    "Arquitectura",
    "Compatibilidad eléctrica",
    "Requisitos y selección",
    "Auditoría y BOM",
    "Modelos y ecuaciones",
    "Catálogo de atributos",
    "Datasheets de módulos FV",
    "Comparación de módulos FV",
]

with st.sidebar:
    st.markdown("## ☀️ Solar Energy Systems Engine")
    st.caption("Diseño, selección y verificación eléctrica")
    selected_workspace = st.radio(
        "Espacio de trabajo",
        ["Diseñador de sistema", "Herramientas avanzadas"],
        index=0,
        key="ese_primary_navigation_v2",
        label_visibility="collapsed",
    )
    if selected_workspace == "Diseñador de sistema":
        selected_page = "Diseñador de sistema"
    else:
        selected_page = st.selectbox(
            "Herramienta",
            ADVANCED_PAGE_OPTIONS,
            key="ese_advanced_tool_v1",
        )
    st.divider()
    with st.expander("Estado del catálogo", expanded=False):
        c1, c2 = st.columns(2)
        c1.metric("Tipos", len(get_component_types()))
        c2.metric("Atributos", len(get_attributes()))
        c3, c4 = st.columns(2)
        c3.metric("Ecuaciones", len(get_formulas()))
        c4.metric("Equipos del proyecto", len(st.session_state["ese_components"]))
    st.caption(
        "La selección principal vive en un único proyecto. Las herramientas avanzadas "
        "amplían el análisis sin fragmentar el configurador."
    )

header, meta = st.columns([5, 1])
with header:
    st.title("Solar Energy Systems Engine")
    st.caption("Diseño FV · selección · ecuaciones · compatibilidad · dimensionamiento eléctrico · auditoría")
with meta:
    st.caption(f"Build {APP_BUILD_ID}")

issues = validate_catalogs()
if issues:
    st.error("El catálogo base presenta referencias inconsistentes. Las fórmulas afectadas no deben utilizarse.")
    with st.expander("Detalles"):
        for issue in issues:
            st.write(f"- {issue}")

if selected_page == "Diseñador de sistema":
    render_inverse_design_page()
elif selected_page == "Proyecto solar":
    render_project_page()
elif selected_page == "Configuración FV":
    render_pv_design_page()
elif selected_page == "Almacenamiento y conversión":
    render_storage_conversion_page()
elif selected_page == "Conductores · caída de tensión":
    render_conductor_design_page()
elif selected_page == "Catálogo de componentes":
    render_universal_catalog_page()
elif selected_page == "Documentación solar":
    render_documents_page()
elif selected_page == "Arquitectura":
    render_architecture_page()
elif selected_page == "Compatibilidad eléctrica":
    render_compatibility_page()
elif selected_page == "Requisitos y selección":
    render_requirements_page()
elif selected_page == "Auditoría y BOM":
    render_audit_page()
elif selected_page == "Modelos y ecuaciones":
    render_formula_page(REPOSITORY_ROOT)
elif selected_page == "Catálogo de atributos":
    render_attribute_catalog_page()
elif selected_page == "Datasheets de módulos FV":
    render_products_page(REPOSITORY_ROOT)
elif selected_page == "Comparación de módulos FV":
    render_comparison_page()

st.divider()
st.caption(
    "PASS = reglas verificadas con datos suficientes · FAIL = incumplimiento demostrado · "
    "HOLD = evidencia insuficiente o regla de dominio pendiente. La marca comercial no determina compatibilidad."
)
