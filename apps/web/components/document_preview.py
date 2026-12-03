import streamlit as st


def render_document_preview(result: dict) -> None:
    """Keep raw extracted content out of the main workflow; expose it on demand."""
    pages = result.get("pages", [])
    diagnostics = result.get("extraction_diagnostics", {})
    tables_found = diagnostics.get(
        "tables_detected",
        sum(len(page.get("tables", [])) for page in pages),
    )

    with st.expander("Diagnóstico del documento y contenido original", expanded=False):
        st.caption(
            f"Archivo: {result.get('original_name', result.get('file_name', '—'))} · "
            f"Parser: {result.get('parser_version', '—')}"
        )
        st.write(
            {
                "Páginas": result.get("page_count", len(pages)),
                "Caracteres de texto extraídos": diagnostics.get(
                    "text_character_count",
                    sum(len(page.get("text", "")) for page in pages),
                ),
                "Tablas detectadas": tables_found,
                "Filas tabulares": diagnostics.get("table_rows_detected", "—"),
                "Imágenes incrustadas": diagnostics.get("images_detected", 0),
                "Páginas que requieren OCR": result.get("ocr_required_pages", []),
            }
        )

        for page in pages:
            page_number = page.get("page_number", "—")
            page_tables = page.get("tables", [])
            title = f"Página {page_number} · {len(page_tables)} tabla(s)"
            with st.expander(title, expanded=False):
                for table in page_tables:
                    st.markdown(
                        f"**{table.get('table_name', 'Tabla detectada')}**"
                    )
                    rows = table.get("rows", [])
                    if rows:
                        st.dataframe(
                            rows,
                            use_container_width=True,
                            hide_index=True,
                        )
                    else:
                        st.caption("La detección no recuperó filas.")

                raw_text = (page.get("text") or "").strip()
                if raw_text:
                    with st.expander("Ver texto extraído de la página", expanded=False):
                        st.code(raw_text[:20_000], language="text")
                        if len(raw_text) > 20_000:
                            st.caption(
                                "Vista limitada a 20 000 caracteres; "
                                "el archivo original permanece sin modificar."
                            )
                else:
                    st.info("No se extrajo texto seleccionable de esta página.")

                table_error = page.get("table_detection_error")
                if table_error:
                    st.caption(f"Diagnóstico de tablas: {table_error}")
