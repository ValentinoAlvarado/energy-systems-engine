import streamlit as st


def render_attribute_candidates(result: dict) -> None:
    candidates = result.get("attribute_candidates", [])
    st.markdown("**Candidatos de atributos técnicos**")

    if not candidates:
        st.info(
            "No se encontraron parámetros PV reconocidos por las reglas actuales. "
            "Esto no demuestra que el datasheet carezca de esos parámetros."
        )
        return

    rows = []
    for candidate in candidates:
        provenance = candidate["provenance"]
        rows.append(
            {
                "Parámetro": candidate["canonical_name"],
                "Valor normalizado": candidate["value"],
                "Unidad": candidate["unit"],
                "Condición": candidate["reference_condition"] or "No identificada",
                "Página": provenance["page_number"],
                "Estado": candidate["verification_status"],
            }
        )

    st.dataframe(rows, use_container_width=True, hide_index=True)
    st.warning(
        "Todos los valores son candidatos extraídos automáticamente. "
        "Permanecen sin verificar y no deben utilizarse todavía como restricciones "
        "de diseño ni como datos certificados."
    )

    for index, candidate in enumerate(candidates, start=1):
        provenance = candidate["provenance"]
        title = (
            f"{index}. {candidate['canonical_name']} — "
            f"página {provenance['page_number']}"
        )
        with st.expander(title):
            st.write(
                {
                    "original_value": candidate["original_value"],
                    "normalized_value": candidate["value"],
                    "normalized_unit": candidate["unit"],
                    "reference_condition": candidate["reference_condition"],
                    "verification_status": candidate["verification_status"],
                    "extraction_method": provenance["extraction_method"],
                    "parser_version": provenance["parser_version"],
                }
            )
            st.caption("Evidencia textual")
            st.code(candidate["evidence_text"])
