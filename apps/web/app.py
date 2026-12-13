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

APP_BUILD_ID = "ESE-SOLAR-ENGINE-2.4-CENTERED-PRODUCT-MEDIA"

st.set_page_config(
    page_title="Solar Energy Systems Engine",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      /* ESE compact engineering workspace: full-width, consistent density. */
      .block-container,
      [data-testid="stMainBlockContainer"] {
        width: 100%;
        max-width: none !important;
        padding-top: .55rem !important;
        padding-bottom: .85rem !important;
        padding-left: clamp(.8rem, 1.35vw, 1.35rem) !important;
        padding-right: clamp(.8rem, 1.35vw, 1.35rem) !important;
      }

      [data-testid="stSidebar"] {
        border-right: 1px solid rgba(128,128,128,.22);
      }
      [data-testid="stSidebar"] > div:first-child {
        padding-top: .8rem;
      }

      /* One typography scale across all modules. */
      .stApp, .stApp p, .stApp label, .stApp li {
        line-height: 1.35;
      }
      .stApp p {
        margin-top: 0;
        margin-bottom: .32rem;
      }
      .stApp h1 {
        font-size: 1.65rem !important;
        line-height: 1.16 !important;
        margin-top: .1rem !important;
        margin-bottom: .25rem !important;
      }
      .stApp h2 {
        font-size: 1.32rem !important;
        line-height: 1.2 !important;
        margin-top: .55rem !important;
        margin-bottom: .28rem !important;
      }
      .stApp h3 {
        font-size: 1.08rem !important;
        line-height: 1.22 !important;
        margin-top: .42rem !important;
        margin-bottom: .22rem !important;
      }
      .stCaption, [data-testid="stCaptionContainer"] {
        font-size: .78rem;
        line-height: 1.3;
        margin-top: 0;
        margin-bottom: .15rem;
      }

      /* Compact, predictable vertical and horizontal rhythm. */
      [data-testid="stVerticalBlock"] {
        gap: .48rem !important;
      }
      [data-testid="stHorizontalBlock"] {
        gap: .7rem !important;
        align-items: flex-start;
      }
      [data-testid="stElementContainer"] {
        margin-bottom: .08rem !important;
      }
      hr {
        margin: .55rem 0 !important;
      }

      /* Uniform surfaces and metrics. */
      [data-testid="stMetric"] {
        border: 1px solid rgba(128,128,128,.22);
        border-radius: 7px;
        padding: .38rem .58rem;
        min-height: 4.2rem;
      }
      [data-testid="stMetricLabel"] {
        font-size: .76rem;
      }
      [data-testid="stMetricValue"] {
        font-size: 1.35rem;
      }
      [data-testid="stExpander"] {
        border: 1px solid rgba(128,128,128,.2);
        border-radius: 7px;
      }
      [data-testid="stExpander"] summary {
        padding: .48rem .68rem;
        font-size: .88rem;
      }
      [data-testid="stAlert"] {
        padding: .55rem .75rem;
        border-radius: 7px;
      }

      /* Inputs, buttons and tables share the same compact geometry. */
      div[data-baseweb="input"] > div,
      div[data-baseweb="select"] > div {
        min-height: 2.25rem;
        border-radius: 6px;
      }
      textarea {
        border-radius: 6px !important;
      }
      div.stButton > button,
      div.stDownloadButton > button,
      [data-testid="stFormSubmitButton"] button {
        min-height: 2.15rem;
        padding: .32rem .72rem;
        border-radius: 6px;
        font-size: .86rem;
      }
      [data-testid="stDataFrame"],
      [data-testid="stTable"] {
        margin-top: .12rem;
        margin-bottom: .28rem;
      }
      [data-testid="stDataFrame"] [role="grid"] {
        font-size: .82rem;
      }

      /* Product media frame: same size, full card width, centered, never cropped. */
      [data-testid="stImage"] {
        width: 100% !important;
        height: 10.2rem !important;
        min-height: 10.2rem !important;
        box-sizing: border-box !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        overflow: hidden !important;
        margin: .05rem 0 .35rem !important;
        padding: .45rem !important;
        background: rgba(128,128,128,.055);
        border: 1px solid rgba(128,128,128,.16);
        border-radius: 8px;
      }
      [data-testid="stImage"] > div {
        width: 100% !important;
        height: 100% !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
      }
      [data-testid="stImage"] img {
        display: block !important;
        width: 100% !important;
        height: 100% !important;
        max-width: 100% !important;
        max-height: 100% !important;
        object-fit: contain !important;
        object-position: center center !important;
        margin: auto !important;
      }
      .ese-product-image-placeholder {
        width: 100%;
        height: 10.2rem;
        box-sizing: border-box;
        display: flex;
        align-items: center;
        justify-content: center;
        flex-direction: column;
        gap: .35rem;
        margin: .05rem 0 .35rem;
        background: rgba(128,128,128,.055);
        border: 1px dashed rgba(128,128,128,.35);
        border-radius: 8px;
      }
      .ese-product-image-icon {
        font-size: 2.5rem;
        line-height: 1;
      }
      .ese-product-image-label {
        font-size: .63rem;
        letter-spacing: .07em;
        opacity: .66;
      }
      [data-testid="stCaptionContainer"] {
        font-size: .7rem !important;
        line-height: 1.2 !important;
        margin-top: -.05rem !important;
        margin-bottom: .25rem !important;
      }

      [data-testid="stTabs"] {
        margin-top: .05rem;
      }
      [data-testid="stTab"] {
        padding: .42rem .72rem;
        font-size: .86rem;
      }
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
