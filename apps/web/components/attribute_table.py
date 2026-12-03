import streamlit as st

def render_attribute_placeholder(result: dict) -> None:
    st.markdown("**Atributos detectados**")
    st.caption("La extracción de atributos técnicos estructurados todavía no está habilitada. No se presentan valores inferidos como hechos.")
    st.json({"document": result["original_name"], "attribute_extraction": "PENDING_IMPLEMENTATION"})