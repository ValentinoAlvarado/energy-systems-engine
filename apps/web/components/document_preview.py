import streamlit as st


def render_document_preview(result: dict) -> None:
    file_type = result.get("file_type", "DOCUMENT")
    st.caption(
        f"{result['original_name']} · {file_type} · "
        f"almacenado como {result['stored_name']}"
    )

    if result.get("ocr_required_pages"):
        st.warning(
            "Este archivo o algunas de sus páginas requieren OCR. "
            "El OCR aún no está habilitado; no se han inventado datos."
        )

    tables_found = 0
    for page in result.get("pages", []):
        tables = page.get("tables", [])
        tables_found += len(tables)

        for table in tables:
            with st.expander(
                f"{page.get('unit_label', 'Unidad')} · "
                f"{table.get('table_name', 'Tabla')} — vista tabular original",
                expanded=False,
            ):
                rows = table.get("rows", [])
                if rows:
                    st.dataframe(
                        rows,
                        use_container_width=True,
                        hide_index=True,
                    )

        text = (page.get("text") or "").strip()
        if text:
            with st.expander(
                f"Texto original · {page.get('unit_label', 'Documento')}",
                expanded=False,
            ):
                st.code(text[:12_000], language="text")
                if len(text) > 12_000:
                    st.caption("Vista limitada a los primeros 12 000 caracteres.")

    st.caption(
        f"Unidades documentales: {result.get('content_unit_count', 0)} · "
        f"Tablas detectadas: {tables_found}"
    )
