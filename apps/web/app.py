from __future__ import annotations

import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
repository_root_string = str(REPOSITORY_ROOT)
if repository_root_string not in sys.path:
    sys.path.insert(0, repository_root_string)

import streamlit as st

from energy_engine.catalog.registry import (
    get_attributes,
    get_component_types,
    get_formulas,
    validate_catalogs,
)

APP_BUILD_ID = "ESE-ELECTRICAL-ENGINE-3.0-NATIVE-COMMERCIAL-IOT"

st.set_page_config(
    page_title="Energy Systems Engine",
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

      /* Custom product media: fixed full-width frame; SVG fallback is always local. */
      .ese-product-media-frame {
        position: relative;
        display: block;
        width: 100%;
        height: 10.2rem;
        min-height: 10.2rem;
        box-sizing: border-box;
        overflow: hidden;
        margin: .05rem 0 .35rem;
        padding: .35rem;
        border: 1px solid rgba(128,128,128,.18);
        border-radius: 8px;
        background: rgba(128,128,128,.055);
      }
      .ese-product-illustration {
        position: absolute;
        inset: .35rem;
        display: flex;
        align-items: center;
        justify-content: center;
        width: auto;
        height: auto;
        pointer-events: none;
      }
      .ese-product-illustration svg {
        display: block;
        width: 100%;
        height: 100%;
        object-fit: contain;
      }
      .ese-product-photo {
        position: absolute;
        z-index: 2;
        inset: .35rem;
        width: auto;
        height: auto;
        background-color: transparent;
        background-repeat: no-repeat;
        background-position: center center;
        background-size: contain;
        pointer-events: none;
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
    "Estudios técnicos y liberación",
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
    st.markdown("## ⚡ Energy Systems Engine")
    st.caption("Diseño eléctrico · equipos comerciales · conectividad IoT nativa")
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
    st.title("Energy Systems Engine")
    st.caption("Diseño de potencia · selección OEM · instrumentación · conectividad IoT · compatibilidad · auditoría")
with meta:
    st.caption(f"Build {APP_BUILD_ID}")

@st.cache_data(show_spinner=False)
def _cached_catalog_validation() -> tuple[str, ...]:
    return tuple(validate_catalogs())


issues = _cached_catalog_validation()
if issues:
    st.error("El catálogo base presenta referencias inconsistentes. Las fórmulas afectadas no deben utilizarse.")
    with st.expander("Detalles"):
        for issue in issues:
            st.write(f"- {issue}")

if selected_page == "Diseñador de sistema":
    with st.spinner("Cargando el motor de diseño eléctrico..."):
        from apps.web.views.inverse_design import render_inverse_design_page
    render_inverse_design_page()
elif selected_page == "Proyecto solar":
    from apps.web.views.universal_workspace import render_project_page
    render_project_page()
elif selected_page == "Configuración FV":
    from apps.web.views.pv_design import render_pv_design_page
    render_pv_design_page()
elif selected_page == "Almacenamiento y conversión":
    from apps.web.views.storage_conversion import render_storage_conversion_page
    render_storage_conversion_page()
elif selected_page == "Conductores · caída de tensión":
    from apps.web.views.conductor_design import render_conductor_design_page
    render_conductor_design_page()
elif selected_page == "Estudios técnicos y liberación":
    from apps.web.views.engineering_studies import render_engineering_studies_page
    render_engineering_studies_page()
elif selected_page == "Catálogo de componentes":
    from apps.web.views.universal_workspace import render_universal_catalog_page
    render_universal_catalog_page()
elif selected_page == "Documentación solar":
    from apps.web.views.universal_workspace import render_documents_page
    render_documents_page()
elif selected_page == "Arquitectura":
    from apps.web.views.universal_workspace import render_architecture_page
    render_architecture_page()
elif selected_page == "Compatibilidad eléctrica":
    from apps.web.views.universal_workspace import render_compatibility_page
    render_compatibility_page()
elif selected_page == "Requisitos y selección":
    from apps.web.views.universal_workspace import render_requirements_page
    render_requirements_page()
elif selected_page == "Auditoría y BOM":
    from apps.web.views.universal_workspace import render_audit_page
    render_audit_page()
elif selected_page == "Modelos y ecuaciones":
    from apps.web.views.catalogs import render_formula_page
    render_formula_page(REPOSITORY_ROOT)
elif selected_page == "Catálogo de atributos":
    from apps.web.views.catalogs import render_attribute_catalog_page
    render_attribute_catalog_page()
elif selected_page == "Datasheets de módulos FV":
    from apps.web.views.products import render_products_page
    render_products_page(REPOSITORY_ROOT)
elif selected_page == "Comparación de módulos FV":
    from apps.web.views.comparison import render_comparison_page
    render_comparison_page()

st.divider()
st.caption(
    "PASS = reglas verificadas con datos suficientes · FAIL = incumplimiento demostrado · "
    "HOLD = evidencia insuficiente o regla de dominio pendiente. La marca comercial no determina compatibilidad."
)
