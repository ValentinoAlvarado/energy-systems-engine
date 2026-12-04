from __future__ import annotations

import hashlib
import re
from datetime import date
from pathlib import Path
from typing import Any

import streamlit as st

from apps.web.components.attribute_table import render_attribute_candidates
from apps.web.components.document_preview import render_document_preview
from apps.web.services.upload_service import save_and_extract
from energy_engine.datasheet_parser.pipeline import DatasheetIngestionPipeline
from energy_engine.selection.pv_selection import product_record_from_candidates


def _register_product(
    result: dict[str, Any],
    model: str,
    metadata: dict[str, Any],
) -> None:
    product_id = f"{result.get('source_sha256') or result['file_name']}:{model}"
    record = product_record_from_candidates(
        product_id=product_id,
        source_file=result.get("original_name", result["file_name"]),
        source_sha256=result.get("source_sha256"),
        model=model,
        candidates=result.get("attribute_candidates", []),
    )
    record["manufacturer"] = metadata["manufacturer"] or None
    record["brand"] = metadata["brand"] or None
    record["offer"] = {
        "price_pen": metadata["price_pen"] or None,
        "seller": metadata["seller"] or None,
        "price_date": metadata["price_date"].isoformat(),
        "source_reference": metadata["source_reference"] or None,
        "price_basis": metadata["price_basis"],
        "availability": metadata["availability"],
        "warranty_years": metadata["warranty_years"] or None,
    }
    st.session_state["comparison_products"][product_id] = record


def render_products_page(repository_root: Path) -> None:
    st.header("Productos")
    st.caption(
        "Incorpora datasheets, identifica la variante y registra una oferta comercial."
    )

    uploads = st.file_uploader(
        "Datasheets PDF",
        type=["pdf"],
        accept_multiple_files=True,
        help="Hasta 50 MB por archivo. La extracción automática activa está especializada en módulos FV.",
        key="product_datasheet_uploader",
    )

    if uploads:
        storage_dir = repository_root / "data" / "inbox" / "datasheets"
        for uploaded in uploads:
            file_bytes = uploaded.getvalue()
            document_key = hashlib.sha256(file_bytes).hexdigest()
            with st.container(border=True):
                st.markdown(f"**{Path(uploaded.name).name}**")
                try:
                    if document_key not in st.session_state["ingested_documents"]:
                        result = save_and_extract(uploaded, storage_dir)
                        st.session_state["ingested_documents"][document_key] = result
                    else:
                        result = st.session_state["ingested_documents"][document_key]

                    available_models = result.get("available_models", [])
                    selected_model: str | None = result.get("selected_model")

                    if len(available_models) > 1:
                        filename_numbers = set(
                            re.findall(r"(?<!\d)\d{2,4}(?!\d)", uploaded.name)
                        )
                        suggestion = next(
                            (
                                model for model in available_models
                                if any(number in model for number in filename_numbers)
                            ),
                            None,
                        )
                        options = ["Seleccionar variante"] + available_models
                        suggested_index = options.index(suggestion) if suggestion else 0
                        selected_model = st.selectbox(
                            "Variante / MPN",
                            options,
                            index=suggested_index,
                            key=f"{document_key}-product-model",
                        )
                        if selected_model == "Seleccionar variante":
                            selected_model = None
                        elif result.get("selected_model") != selected_model:
                            result = DatasheetIngestionPipeline().extract_for_model(
                                result,
                                selected_model,
                            )
                            st.session_state["ingested_documents"][document_key] = result
                    elif len(available_models) == 1:
                        selected_model = available_models[0]
                        st.caption(f"MPN identificado: {selected_model}")
                    else:
                        selected_model = st.text_input(
                            "Modelo / MPN",
                            key=f"{document_key}-manual-model",
                        ).strip() or None

                    diagnostics = result.get("extraction_diagnostics", {})
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Páginas", result.get("page_count", 0))
                    m2.metric("Tablas", diagnostics.get("tables_detected", 0))
                    m3.metric("Atributos reconocidos", result.get("attribute_candidate_count", 0))

                    message = result.get("extraction_message")
                    if result.get("extraction_status") == "CANDIDATES_FOUND":
                        st.success(message or "Extracción completada.")
                    elif message:
                        st.warning(message)

                    if selected_model:
                        product_id = (
                            f"{result.get('source_sha256') or result['file_name']}:{selected_model}"
                        )
                        existing = st.session_state["comparison_products"].get(product_id, {})
                        offer = existing.get("offer") or {}
                        with st.form(f"product-offer-{document_key}-{re.sub(r'[^A-Za-z0-9_-]', '-', selected_model)}"):
                            col1, col2 = st.columns(2)
                            manufacturer = col1.text_input(
                                "Fabricante",
                                value=existing.get("manufacturer") or "",
                                placeholder="Ej. Canadian Solar",
                            )
                            brand = col2.text_input(
                                "Marca comercial",
                                value=existing.get("brand") or "",
                                placeholder="Marca / distribuidor",
                            )
                            st.markdown("**Oferta comercial · Perú**")
                            p1, p2, p3 = st.columns(3)
                            price = p1.number_input(
                                "Precio unitario (PEN)",
                                min_value=0.0,
                                value=float(offer.get("price_pen") or 0.0),
                                step=10.0,
                            )
                            seller = p2.text_input(
                                "Vendedor",
                                value=offer.get("seller") or "",
                            )
                            quote_date = p3.date_input(
                                "Fecha de consulta",
                                value=(
                                    date.fromisoformat(offer["price_date"])
                                    if offer.get("price_date")
                                    else date.today()
                                ),
                            )
                            q1, q2 = st.columns(2)
                            reference = q1.text_input(
                                "URL / referencia de cotización",
                                value=offer.get("source_reference") or "",
                            )
                            price_basis_options = [
                                "No especificada",
                                "Precio publicado",
                                "Cotización formal",
                                "Incluye IGV",
                                "Incluye IGV y flete",
                            ]
                            old_basis = offer.get("price_basis", "No especificada")
                            price_basis = q2.selectbox(
                                "Base del precio",
                                price_basis_options,
                                index=price_basis_options.index(old_basis)
                                if old_basis in price_basis_options else 0,
                            )
                            warranty = st.number_input(
                                "Garantía declarada (años)",
                                min_value=0.0,
                                value=float(offer.get("warranty_years") or 0.0),
                                step=1.0,
                            )
                            availability_options = [
                                "No verificada",
                                "Disponible",
                                "Por cotizar",
                                "Sin stock",
                            ]
                            old_availability = offer.get("availability", "No verificada")
                            availability = st.selectbox(
                                "Disponibilidad",
                                availability_options,
                                index=availability_options.index(old_availability)
                                if old_availability in availability_options else 0,
                            )
                            submitted = st.form_submit_button(
                                "Registrar producto",
                                type="primary",
                                use_container_width=True,
                            )

                        if submitted:
                            if not result.get("attribute_candidates"):
                                st.error("No se registra un producto sin atributos técnicos identificados.")
                            else:
                                _register_product(
                                    result,
                                    selected_model,
                                    {
                                        "manufacturer": manufacturer.strip(),
                                        "brand": brand.strip(),
                                        "price_pen": float(price),
                                        "seller": seller.strip(),
                                        "price_date": quote_date,
                                        "source_reference": reference.strip(),
                                        "price_basis": price_basis,
                                        "warranty_years": float(warranty),
                                        "availability": availability,
                                    },
                                )
                                st.success(f"{selected_model} quedó registrado en la comparación.")
                    else:
                        st.info("Selecciona una variante exacta para registrar el producto.")

                    with st.expander("Ver atributos extraídos", expanded=True):
                        render_attribute_candidates(result, document_key)
                    with st.expander("Diagnóstico del PDF", expanded=False):
                        render_document_preview(result)

                except Exception as exc:
                    st.error(f"No se pudo procesar el PDF: {type(exc).__name__}: {exc}")

    products = list(st.session_state["comparison_products"].values())
    st.divider()
    st.subheader("Productos registrados en esta sesión")
    if products:
        import pandas as pd

        st.dataframe(
            [
                {
                    "Fabricante": item.get("manufacturer") or "—",
                    "Marca": item.get("brand") or "—",
                    "Modelo / MPN": item.get("model"),
                    "Pmax (W)": item.get("pmax_w"),
                    "Precio (PEN)": (item.get("offer") or {}).get("price_pen"),
                    "Vendedor": (item.get("offer") or {}).get("seller"),
                }
                for item in products
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.caption("Aún no hay productos registrados.")
