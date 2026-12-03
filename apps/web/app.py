from pathlib import Path
import streamlit as st
from apps.web.services.upload_service import save_and_extract
from apps.web.components.document_preview import render_document_preview
from apps.web.components.attribute_table import render_attribute_placeholder

st.set_page_config(page_title="Energy Systems Engine", page_icon="⚡", layout="wide")
st.title("Energy Systems Engine")
st.caption("Ingesta de datasheets · Normalización · Validación de ingeniería")

with st.sidebar:
    st.subheader("Espacio de trabajo")
    st.write("Prototipo local · extracción PDF con trazabilidad")
    st.info("La IA será un adaptador de extracción. Las decisiones técnicas pertenecen al motor determinista.")

st.header("1. Incorporar componentes")
uploads = st.file_uploader(
    "Arrastra aquí los datasheets o selecciónalos desde tu equipo",
    type=["pdf"], accept_multiple_files=True,
    help="Primera versión: PDF con texto seleccionable. Los documentos escaneados se marcan para OCR."
)

if uploads:
    storage_dir = Path("data/inbox/datasheets")
    storage_dir.mkdir(parents=True, exist_ok=True)
    st.success(f"{len(uploads)} documento(s) recibido(s).")
    for uploaded in uploads:
        with st.expander(uploaded.name, expanded=True):
            try:
                result = save_and_extract(uploaded, storage_dir)
                c1, c2, c3 = st.columns(3)
                c1.metric("Páginas", result["page_count"])
                c2.metric("Estado", result["status"])
                c3.metric("Páginas que requieren OCR", len(result["ocr_required_pages"]))
                render_document_preview(result)
                render_attribute_placeholder(result)
            except Exception as exc:
                st.error(f"No se pudo procesar {uploaded.name}: {exc}")
else:
    st.info("Carga uno o varios PDF para iniciar la inspección en esta misma página.")

st.divider()
st.header("2. Próximas etapas del flujo")
st.write("Los documentos ingresados pasarán por extracción estructurada, revisión de procedencia, validación de unidades y reglas deterministas antes de alimentar compatibilidad y optimización.")