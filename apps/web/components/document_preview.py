import streamlit as st

def render_document_preview(result: dict) -> None:
    st.caption(f"Archivo almacenado como {result['stored_name']}")
    if result["ocr_required_pages"]:
        st.warning("Hay páginas sin texto seleccionable. Requieren OCR antes de extraer atributos.")
    for page in result["pages"]:
        with st.container(border=True):
            st.markdown(f"**Página {page['page_number']}**")
            text = page["text"] or "Sin texto extraíble."
            st.text_area("Texto extraído", text, height=140, key=f"{result['stored_name']}-{page['page_number']}", disabled=True)