import hashlib
import re
import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
repository_root_string = str(REPOSITORY_ROOT)
if repository_root_string not in sys.path:
    sys.path.insert(0, repository_root_string)

import streamlit as st

from apps.web.components.attribute_table import render_attribute_candidates
from apps.web.components.document_preview import render_document_preview
from apps.web.services.upload_service import save_and_extract
from energy_engine.datasheet_parser.pipeline import DatasheetIngestionPipeline


st.set_page_config(
    page_title="Energy Systems Engine",
    page_icon="⚡",
    layout="wide",
)

if "ingested_documents" not in st.session_state:
    st.session_state["ingested_documents"] = {}

st.title("Energy Systems Engine")
st.caption(
    "Selección técnica de componentes energéticos · "
    "lectura de datasheets · extracción trazable"
)

with st.sidebar:
    st.subheader("Espacio de trabajo")
    st.write("Análisis documental de componentes fotovoltaicos")
    st.info(
        "Los datos extraídos se muestran en campos de solo lectura. "
        "Cada valor conserva su evidencia y permanece sin verificar "
        "hasta contrastarlo con la fuente OEM."
    )
    st.metric("Documentos de esta sesión", len(st.session_state["ingested_documents"]))
    st.caption(
        "Cobertura actual del parser: parámetros de módulos fotovoltaicos. "
        "Las demás familias requieren extractores especializados."
    )

st.header("1. Incorporar datasheets")
st.write(
    "Carga una o varias fichas técnicas PDF. El sistema extrae texto y tablas "
    "cuando el PDF contiene contenido seleccionable."
)

uploads = st.file_uploader(
    "Selecciona o arrastra aquí los datasheets",
    type=["pdf"],
    accept_multiple_files=True,
    help=(
        "Admite varios PDF de hasta 50 MB cada uno. "
        "Los PDF escaneados o tablas incrustadas como imagen requieren OCR."
    ),
    key="datasheet_uploader",
)

if not uploads:
    st.info("Aún no hay documentos cargados.")
else:
    storage_dir = REPOSITORY_ROOT / "data" / "inbox" / "datasheets"

    for uploaded in uploads:
        raw_bytes = uploaded.getvalue()
        document_key = hashlib.sha256(raw_bytes).hexdigest()

        with st.container(border=True):
            st.markdown(f"### {Path(uploaded.name).name}")
            try:
                if document_key not in st.session_state["ingested_documents"]:
                    result = save_and_extract(uploaded, storage_dir)
                    st.session_state["ingested_documents"][document_key] = result
                else:
                    result = st.session_state["ingested_documents"][document_key]

                available_models = result.get("available_models", [])
                if len(available_models) > 1:
                    # Suggest a variant only when its model number is present
                    # in the uploaded filename. Keep the choice visible/editable.
                    filename_numbers = set(re.findall(r"(?<!\\d)\\d{2,4}(?!\\d)", uploaded.name))
                    suggested_model = next(
                        (
                            model for model in available_models
                            if any(number in model for number in filename_numbers)
                        ),
                        None,
                    )
                    choices = ["Seleccionar modelo exacto"] + available_models
                    suggested_index = (
                        choices.index(suggested_model)
                        if suggested_model in choices
                        else 0
                    )
                    selection_key = f"{document_key}-target-model"
                    selected_model = st.selectbox(
                        "La ficha contiene varias variantes. Selecciona el MPN exacto:",
                        choices,
                        index=suggested_index,
                        key=selection_key,
                    )
                    if suggested_model and selected_model == suggested_model:
                        st.info(
                            f"Preselección por el nombre del archivo: {suggested_model}. "
                            "Comprueba que sea la variante que necesitas."
                        )
                    if selected_model != "Seleccionar modelo exacto":
                        if result.get("selected_model") != selected_model:
                            result = DatasheetIngestionPipeline().extract_for_model(
                                result,
                                selected_model,
                            )
                            st.session_state["ingested_documents"][document_key] = result
                elif len(available_models) == 1:
                    st.caption(f"Modelo detectado: {available_models[0]}")
                else:
                    st.caption("Modelo/MPN: no identificado automáticamente")

                diagnostics = result.get("extraction_diagnostics", {})
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Páginas", result.get("page_count", 0))
                c2.metric("Tablas detectadas", diagnostics.get("tables_detected", 0))
                c3.metric("Atributos reconocidos", result.get("attribute_candidate_count", 0))
                c4.metric("Páginas con OCR pendiente", len(result.get("ocr_required_pages", [])))

                status_messages = {
                    "CANDIDATES_FOUND": ("success", result.get("extraction_message", "")),
                    "TABLES_DETECTED_NO_MATCH": ("warning", result.get("extraction_message", "")),
                    "OCR_REQUIRED": ("warning", result.get("extraction_message", "")),
                    "IMAGE_CONTENT_REVIEW": ("warning", result.get("extraction_message", "")),
                    "NO_RECOGNIZED_ATTRIBUTES": ("warning", result.get("extraction_message", "")),
                }
                message_type, message = status_messages.get(
                    result.get("extraction_status"),
                    ("info", "Documento procesado."),
                )
                if message:
                    getattr(st, message_type)(message)

                render_attribute_candidates(result, document_key)
                render_document_preview(result)

            except Exception as exc:
                st.error(
                    f"No se pudo procesar {Path(uploaded.name).name}: "
                    f"{type(exc).__name__}: {exc}"
                )

st.divider()
st.caption(
    "La extracción identifica candidatos documentales; no certifica prestaciones, "
    "compatibilidad ni seguridad del componente."
)
