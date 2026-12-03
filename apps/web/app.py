from pathlib import Path
import sys

# Streamlit Cloud may execute this script with apps/web as sys.path[0].
# Add the repository root explicitly so the apps.web package resolves
# consistently in local, test, and hosted execution environments.
REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
repository_root_string = str(REPOSITORY_ROOT)
if repository_root_string not in sys.path:
    sys.path.insert(0, repository_root_string)

import streamlit as st

from apps.web.components.attribute_table import render_attribute_candidates
from apps.web.components.document_preview import render_document_preview
from apps.web.services.upload_service import save_and_extract

st.set_page_config(
    page_title="Energy Systems Engine",
    page_icon="⚡",
    layout="wide",
)
st.title("Energy Systems Engine")
st.caption("Ingesta de datasheets · Normalización · Validación de ingeniería")

with st.sidebar:
    st.subheader("Espacio de trabajo")
    st.write("Prototipo local · extracción PDF con trazabilidad")
    st.info(
        "La extracción de esta versión identifica candidatos PV mediante reglas. "
        "Las decisiones técnicas pertenecen al motor determinista."
    )

st.header("1. Incorporar componentes")
uploads = st.file_uploader(
    "Arrastra aquí los datasheets o selecciónalos desde tu equipo",
    type=["pdf"],
    accept_multiple_files=True,
    help=(
        "Se admiten varios PDF. La primera versión extrae texto seleccionable "
        "y reconoce un conjunto inicial de parámetros fotovoltaicos."
    ),
)

if uploads:
    storage_dir = Path("data/inbox/datasheets")
    storage_dir.mkdir(parents=True, exist_ok=True)
    st.success(f"{len(uploads)} documento(s) recibido(s).")

    for uploaded in uploads:
        with st.expander(uploaded.name, expanded=True):
            try:
                result = save_and_extract(uploaded, storage_dir)
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Páginas", result["page_count"])
                c2.metric("Estado PDF", result["status"])
                c3.metric(
                    "Páginas que requieren OCR",
                    len(result["ocr_required_pages"]),
                )
                c4.metric(
                    "Candidatos PV",
                    result["attribute_candidate_count"],
                )
                render_document_preview(result)
                render_attribute_candidates(result)
            except Exception as exc:
                st.error(f"No se pudo procesar {uploaded.name}: {exc}")
else:
    st.info(
        "Carga uno o varios PDF para inspeccionar su texto y detectar "
        "candidatos de parámetros fotovoltaicos en esta misma página."
    )

st.divider()
st.header("2. Alcance de esta versión")
st.write(
    "La extracción actual es conservadora y basada en etiquetas textuales. "
    "Conserva evidencia y página de origen; no usa IA ni declara verificados "
    "los valores extraídos. Las tablas complejas, PDF escaneados y otros "
    "dominios energéticos requieren etapas adicionales."
)
