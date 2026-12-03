from pathlib import Path
import sys

# Streamlit Cloud may execute this script with apps/web as sys.path[0].
REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
repository_root_string = str(REPOSITORY_ROOT)
if repository_root_string not in sys.path:
    sys.path.insert(0, repository_root_string)

import streamlit as st

from apps.web.components.attribute_table import render_attribute_candidates
from apps.web.components.document_preview import render_document_preview
from apps.web.components.equation_catalog import render_equation_catalog
from apps.web.services.upload_service import save_and_extract
from energy_engine.datasheet_parser.pipeline import DatasheetIngestionPipeline


st.set_page_config(page_title="Energy Systems Engine", page_icon="⚡", layout="wide")

if "ingested_documents" not in st.session_state:
    st.session_state["ingested_documents"] = {}

st.title("Energy Systems Engine")
st.caption(
    "Motor de ingeniería para sistemas energéticos · "
    "documentación, modelos físicos y validación determinista"
)

with st.sidebar:
    st.subheader("Espacio de trabajo")
    st.write("Prototipo de investigación y diseño")
    st.info(
        "La extracción genera candidatos trazables. "
        "Las decisiones de ingeniería requieren validación determinista."
    )
    st.warning(
        "El parser estructurado de atributos de esta versión cubre inicialmente "
        "módulos fotovoltaicos. Manuales de MPPT, baterías, inversores y medidores "
        "se pueden cargar y revisar, pero requieren sus parsers especializados."
    )
    st.metric("Documentos en esta sesión", len(st.session_state["ingested_documents"]))

documents_tab, equations_tab, inventory_tab = st.tabs(
    ["Documentación técnica", "Modelos y ecuaciones", "Inventario documental"]
)

with documents_tab:
    st.header("Incorporación documental")
    st.write(
        "Carga datasheets, manuales, tablas de parámetros y archivos experimentales. "
        "Todos los documentos se incorporan desde esta misma página."
    )

    uploads = st.file_uploader(
        "Selecciona uno o varios documentos técnicos",
        type=["pdf", "docx", "xlsx", "csv", "txt", "png", "jpg", "jpeg", "tif", "tiff"],
        accept_multiple_files=True,
        help=(
            "Formatos: PDF, Word, Excel, CSV, TXT e imágenes. "
            "Límite de 50 MB por archivo. Las imágenes y páginas escaneadas "
            "se marcan para OCR; el OCR aún no está habilitado."
        ),
        key="engineering_documents_uploader",
    )

    if uploads:
        storage_dir = REPOSITORY_ROOT / "data" / "inbox" / "datasheets"
        storage_dir.mkdir(parents=True, exist_ok=True)

        for uploaded in uploads:
            document_key = f"{uploaded.name}-{uploaded.size}"
            with st.expander(f"Documento: {uploaded.name}", expanded=True):
                try:
                    if document_key not in st.session_state["ingested_documents"]:
                        result = save_and_extract(uploaded, storage_dir)
                        st.session_state["ingested_documents"][document_key] = result
                    else:
                        result = st.session_state["ingested_documents"][document_key]

                    available_models = result.get("available_models", [])
                    if len(available_models) > 1:
                        filename_hint = "165" if "165" in uploaded.name else ""
                        suggested_index = next(
                            (
                                index + 1
                                for index, model in enumerate(available_models)
                                if filename_hint and filename_hint in model
                            ),
                            0,
                        )
                        choices = ["Seleccionar modelo"] + available_models
                        selected = st.selectbox(
                            "Modelo exacto al que pertenecen los parámetros",
                            choices,
                            index=suggested_index,
                            key=f"{document_key}-model-select",
                            help=(
                                "La ficha contiene varias columnas de modelos. "
                                "Selecciona el encabezado correspondiente; no se "
                                "mezclarán valores de otros modelos."
                            ),
                        )
                        if selected != "Seleccionar modelo":
                            result = DatasheetIngestionPipeline().extract_for_model(
                                result,
                                selected,
                            )
                            st.session_state["ingested_documents"][document_key] = result
                    elif len(available_models) == 1:
                        st.info(f"Modelo detectado: {available_models[0]}")

                    c1, c2, c3, c4 = st.columns(4)
                    c1.metric("Formato", result.get("file_type", "—"))
                    if result.get("file_type") == "PDF":
                        c2.metric("Páginas", result.get("page_count", 0))
                    else:
                        c2.metric("Secciones / hojas", result.get("content_unit_count", 0))
                    c3.metric("OCR pendiente", len(result.get("ocr_required_pages", [])))
                    c4.metric("Candidatos", result.get("attribute_candidate_count", 0))

                    render_attribute_candidates(result, document_key)
                    render_document_preview(result)
                except Exception as exc:
                    st.error(f"No se pudo procesar {uploaded.name}: {exc}")

with equations_tab:
    equation_path = REPOSITORY_ROOT / "data" / "catalogs" / "equation_catalog.json"
    render_equation_catalog(equation_path)

with inventory_tab:
    st.header("Inventario documental de la sesión")
    documents = list(st.session_state["ingested_documents"].values())
    if not documents:
        st.info("Aún no se han incorporado documentos en esta sesión.")
    else:
        rows = [
            {
                "Documento": item["original_name"],
                "Formato": item["file_type"],
                "Modelo seleccionado": item.get("selected_model") or "No asignado",
                "Candidatos": item["attribute_candidate_count"],
                "Estado": item["status"],
            }
            for item in documents
        ]
        st.dataframe(rows, use_container_width=True, hide_index=True)
