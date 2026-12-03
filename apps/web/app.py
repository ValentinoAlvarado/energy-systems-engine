import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
repository_root_string = str(REPOSITORY_ROOT)
if repository_root_string not in sys.path:
    sys.path.insert(0, repository_root_string)

import pandas as pd
import streamlit as st

from apps.web.components.attribute_table import render_attribute_candidates
from apps.web.components.document_preview import render_document_preview
from apps.web.services.upload_service import save_and_extract
from energy_engine.datasheet_parser.pipeline import DatasheetIngestionPipeline
from energy_engine.selection.pv_selection import (
    build_pv_comparison_rows,
    evaluate_pv_requirements,
    pareto_front_capex_vs_power,
    product_record_from_candidates,
    rank_pv_pareto_front,
)


st.set_page_config(
    page_title="Energy Systems Engine",
    page_icon="⚡",
    layout="wide",
)

SESSION_DEFAULTS = {
    "ingested_documents": {},
    "comparison_products": {},
    "min_pmax_w": 0.0,
    "max_voc_v": 0.0,
    "max_isc_a": 0.0,
    "minimum_system_voltage_rating_v": 0.0,
    "max_mass_kg": 0.0,
}
for state_key, default_value in SESSION_DEFAULTS.items():
    if state_key not in st.session_state:
        st.session_state[state_key] = default_value

st.title("Energy Systems Engine")
st.caption(
    "Selección técnica y económica de componentes energéticos · "
    "datasheets · requisitos · comparación de alternativas"
)

with st.sidebar:
    st.subheader("Espacio de selección")
    st.markdown("**Familia con extracción disponible**")
    st.success("Módulos fotovoltaicos")
    st.markdown("**Familias previstas**")
    st.caption(
        "Inversores · MPPT · baterías/BMS · protecciones · "
        "medición · generación eólica, hidráulica y térmica"
    )
    st.caption(
        "La cobertura de extracción es actualmente específica para módulos FV. "
        "Las demás familias no se procesan todavía con parsers equivalentes."
    )

products_tab, requirements_tab, comparison_tab = st.tabs(
    ["1. Datasheets y productos", "2. Requisitos del proyecto", "3. Comparación y selección"]
)

with products_tab:
    st.header("Incorporar productos")
    st.write(
        "Carga varias fichas técnicas. Cada modelo o variante debe registrarse "
        "como un producto independiente antes de compararlo."
    )
    uploads = st.file_uploader(
        "Selecciona o arrastra los datasheets PDF",
        type=["pdf"],
        accept_multiple_files=True,
        help=(
            "Hasta 50 MB por archivo. La lectura tabular requiere contenido "
            "vectorial o texto seleccionable; el OCR de imágenes aún no está activo."
        ),
        key="datasheet_uploader",
    )

    if not uploads:
        st.info("Incorpora los datasheets de los productos que deseas comparar.")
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
                    selected_model = result.get("selected_model")

                    if len(available_models) > 1:
                        filename_numbers = set(
                            re.findall(r"(?<!\d)\d{2,4}(?!\d)", uploaded.name)
                        )
                        suggested_model = next(
                            (
                                model
                                for model in available_models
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
                        if selected_model == "Seleccionar modelo exacto":
                            selected_model = None
                        elif selected_model != result.get("selected_model"):
                            result = DatasheetIngestionPipeline().extract_for_model(
                                result,
                                selected_model,
                            )
                            st.session_state["ingested_documents"][document_key] = result

                        if suggested_model and selected_model == suggested_model:
                            st.caption(
                                f"Preselección sugerida por el nombre del archivo: "
                                f"{suggested_model}. Verifica la variante antes de añadirla."
                            )
                    elif len(available_models) == 1:
                        selected_model = available_models[0]
                        st.caption(f"Modelo detectado: {selected_model}")
                    else:
                        selected_model = result.get("selected_model")
                        st.caption("El MPN no se identificó automáticamente.")
                        manual_model_key = f"{document_key}-manual-model"
                        manual_model = st.text_input(
                            "Modelo / MPN (introducción manual)",
                            key=manual_model_key,
                            placeholder="Introduce el código exacto del producto",
                        )
                        selected_model = manual_model.strip() or None

                    diagnostics = result.get("extraction_diagnostics", {})
                    metric1, metric2, metric3, metric4 = st.columns(4)
                    metric1.metric("Páginas", result.get("page_count", 0))
                    metric2.metric("Tablas", diagnostics.get("tables_detected", 0))
                    metric3.metric(
                        "Atributos identificados",
                        result.get("attribute_candidate_count", 0),
                    )
                    metric4.metric(
                        "OCR pendiente",
                        len(result.get("ocr_required_pages", [])),
                    )

                    status_messages = {
                        "CANDIDATES_FOUND": st.success,
                        "TABLES_DETECTED_NO_MATCH": st.warning,
                        "OCR_REQUIRED": st.warning,
                        "IMAGE_CONTENT_REVIEW": st.warning,
                        "NO_RECOGNIZED_ATTRIBUTES": st.warning,
                    }
                    show_status = status_messages.get(result.get("extraction_status"))
                    if show_status:
                        show_status(result.get("extraction_message", ""))

                    if selected_model:
                        st.markdown("#### Identificación comercial")
                        st.caption(
                            "Confirma estos datos con la portada o identificación "
                            "del fabricante. Los campos siguientes son editables."
                        )
                        product_id = f"{document_key}:{selected_model}"
                        existing_product = st.session_state["comparison_products"].get(
                            product_id,
                            {},
                        )
                        existing_offer = existing_product.get("offer") or {}
                        form_key = (
                            f"product-form-{document_key}-"
                            f"{re.sub(r'[^A-Za-z0-9_-]', '-', selected_model)}"
                        )
                        with st.form(form_key):
                            id_col1, id_col2 = st.columns(2)
                            manufacturer = id_col1.text_input(
                                "Fabricante",
                                value=existing_product.get("manufacturer") or "",
                                placeholder="Ej. CSUN",
                            )
                            brand = id_col2.text_input(
                                "Marca comercial",
                                value=existing_product.get("brand") or "",
                                placeholder="Ej. RED SOLAR",
                            )
                            st.markdown("#### Oferta comercial en Perú")
                            price_col1, price_col2, price_col3 = st.columns(3)
                            price_pen = price_col1.number_input(
                                "Precio unitario (PEN)",
                                min_value=0.0,
                                value=float(existing_offer.get("price_pen") or 0.0),
                                step=10.0,
                                help=(
                                    "Introduce el precio de una unidad. "
                                    "Cero significa que todavía no hay oferta."
                                ),
                            )
                            seller = price_col2.text_input(
                                "Vendedor / distribuidor",
                                value=existing_offer.get("seller") or "",
                                placeholder="Nombre comercial",
                            )
                            price_date = price_col3.date_input(
                                "Fecha de consulta",
                                value=(
                                    date.fromisoformat(existing_offer["price_date"])
                                    if existing_offer.get("price_date")
                                    else date.today()
                                ),
                            )
                            offer_col1, offer_col2 = st.columns(2)
                            source_reference = offer_col1.text_input(
                                "URL o referencia de la cotización",
                                value=existing_offer.get("source_reference") or "",
                                placeholder="URL, número de cotización o referencia",
                            )
                            price_basis_options = [
                                "No especificada",
                                "Precio publicado",
                                "Cotización formal",
                                "Incluye IGV",
                                "Incluye IGV y flete",
                            ]
                            existing_price_basis = existing_offer.get(
                                "price_basis",
                                "No especificada",
                            )
                            price_basis = offer_col2.selectbox(
                                "Base del precio",
                                price_basis_options,
                                index=(
                                    price_basis_options.index(existing_price_basis)
                                    if existing_price_basis in price_basis_options
                                    else 0
                                ),
                            )
                            warranty_years = st.number_input(
                                "Garantía declarada (años)",
                                min_value=0.0,
                                value=float(existing_offer.get("warranty_years") or 0.0),
                                step=1.0,
                                help=(
                                    "Introduce solo años respaldados por una garantía "
                                    "identificable. Cero = desconocida."
                                ),
                            )
                            availability_options = [
                                "No verificada",
                                "Disponible",
                                "Por cotizar",
                                "Sin stock",
                            ]
                            existing_availability = existing_offer.get(
                                "availability",
                                "No verificada",
                            )
                            availability = st.selectbox(
                                "Disponibilidad declarada",
                                availability_options,
                                index=(
                                    availability_options.index(existing_availability)
                                    if existing_availability in availability_options
                                    else 0
                                ),
                            )
                            submitted = st.form_submit_button(
                                "Añadir producto a la comparación",
                                type="primary",
                                use_container_width=True,
                            )

                        if submitted and not result.get("attribute_candidates"):
                            st.error(
                                "No se puede añadir un producto sin atributos técnicos "
                                "reconocidos. Revisa el modelo y la extracción."
                            )
                        elif submitted:
                            record = product_record_from_candidates(
                                product_id=product_id,
                                source_file=result.get("original_name", uploaded.name),
                                source_sha256=result.get("source_sha256"),
                                model=selected_model,
                                candidates=result.get("attribute_candidates", []),
                            )
                            record["manufacturer"] = manufacturer.strip() or None
                            record["brand"] = brand.strip() or None
                            record["offer"] = {
                                "price_pen": float(price_pen) if price_pen > 0 else None,
                                "seller": seller.strip() or None,
                                "price_date": price_date.isoformat(),
                                "source_reference": source_reference.strip() or None,
                                "price_basis": price_basis,
                                "availability": availability,
                                "warranty_years": (
                                    float(warranty_years) if warranty_years > 0 else None
                                ),
                            }
                            st.session_state["comparison_products"][product_id] = record
                            st.success(
                                f"{selected_model} se añadió a la comparación. "
                                "Puedes cargar otro datasheet o seleccionar otra variante."
                            )
                    else:
                        st.info(
                            "Selecciona un modelo exacto para habilitar su registro "
                            "como producto independiente."
                        )

                    render_attribute_candidates(result, document_key)
                    render_document_preview(result)

                except Exception as exc:
                    st.error(
                        f"No se pudo procesar {Path(uploaded.name).name}: "
                        f"{type(exc).__name__}: {exc}"
                    )

with requirements_tab:
    st.header("Requisitos técnicos del proyecto")
    st.write(
        "Define límites obligatorios antes de comparar. Un dato desconocido "
        "no se considera aprobado; los límites no se compensan con un precio menor."
    )
    req1, req2 = st.columns(2)
    st.session_state["min_pmax_w"] = req1.number_input(
        "Potencia mínima por módulo (W)",
        min_value=0.0,
        value=float(st.session_state["min_pmax_w"]),
        step=5.0,
        help="0 = sin restricción.",
        key="requirement_min_pmax",
    )
    st.session_state["max_voc_v"] = req2.number_input(
        "Tensión Voc máxima por módulo (V)",
        min_value=0.0,
        value=float(st.session_state["max_voc_v"]),
        step=1.0,
        help=(
            "Límite para un módulo individual. Para el string se suman las Voc "
            "de los módulos en serie y se corrige por temperatura. 0 = sin restricción."
        ),
        key="requirement_max_voc",
    )
    req3, req4 = st.columns(2)
    st.session_state["max_isc_a"] = req3.number_input(
        "Corriente Isc máxima por módulo (A)",
        min_value=0.0,
        value=float(st.session_state["max_isc_a"]),
        step=0.5,
        help=(
            "Límite para un módulo individual; no representa la corriente del "
            "arreglo en paralelo ni la entrada del MPPT. 0 = sin restricción."
        ),
        key="requirement_max_isc",
    )
    st.session_state["max_mass_kg"] = req4.number_input(
        "Masa máxima por módulo (kg)",
        min_value=0.0,
        value=float(st.session_state["max_mass_kg"]),
        step=0.5,
        help="0 = sin restricción.",
        key="requirement_max_mass",
    )
    req5, _ = st.columns(2)
    st.session_state["minimum_system_voltage_rating_v"] = req5.number_input(
        "Tensión máxima de sistema que debe soportar el módulo (V)",
        min_value=0.0,
        value=float(st.session_state["minimum_system_voltage_rating_v"]),
        step=10.0,
        help=(
            "El rating del módulo debe ser igual o superior a la tensión máxima "
            "del sistema. No es la tensión Voc del módulo. 0 = sin restricción."
        ),
        key="requirement_system_voltage_rating",
    )
    st.info(
        "Estos requisitos son límites iniciales para módulos FV. "
        "No sustituyen la validación de strings, temperatura, protecciones, "
        "estructura ni compatibilidad con inversores."
    )

with comparison_tab:
    st.header("Comparación de productos")
    products = list(st.session_state["comparison_products"].values())

    if not products:
        st.info(
            "Todavía no hay productos registrados. Añade al menos dos variantes "
            "o productos desde la pestaña «Datasheets y productos»."
        )
    else:
        requirements = {
            "minimum_pmax_w": st.session_state["min_pmax_w"] or None,
            "maximum_voc_v": st.session_state["max_voc_v"] or None,
            "maximum_isc_a": st.session_state["max_isc_a"] or None,
            "minimum_system_voltage_rating_v": (
                st.session_state["minimum_system_voltage_rating_v"] or None
            ),
            "maximum_mass_kg": st.session_state["max_mass_kg"] or None,
        }
        comparison_rows = build_pv_comparison_rows(products, requirements)
        comparison_frame = pd.DataFrame(comparison_rows)

        st.caption(
            f"{len(products)} producto(s) registrados · "
            "precios y disponibilidad introducidos por el usuario."
        )
        st.dataframe(
            comparison_frame,
            use_container_width=True,
            hide_index=True,
        )
        csv_bytes = comparison_frame.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "Exportar comparación CSV",
            data=csv_bytes,
            file_name="energy-systems-engine-comparacion-pv.csv",
            mime="text/csv",
        )
        case_file = {
            "family": "PV_MODULE",
            "requirements": requirements,
            "products": products,
            "exported_on": date.today().isoformat(),
        }
        st.download_button(
            "Exportar expediente JSON con evidencias",
            data=json.dumps(case_file, ensure_ascii=False, indent=2, default=str),
            file_name="energy-systems-engine-expediente-pv.json",
            mime="application/json",
            help="Incluye atributos, procedencia, ofertas y requisitos de esta sesión.",
        )

        st.subheader("Evaluación de requisitos")
        st.caption(
            "CANDIDATE_MEETS_LIMITS = los valores extraídos cumplen los límites, "
            "pero siguen sin verificar. CANDIDATE_DOES_NOT_MEET_LIMITS = un valor "
            "candidato incumple. NOT_VERIFIED = falta un dato exigido. "
            "FEASIBLE solo se reserva para datos verificados."
        )
        for product in products:
            evaluation = evaluate_pv_requirements(product, requirements)
            name = product.get("model") or product.get("source_file")
            with st.expander(f"{name} · {evaluation['status']}"):
                if not evaluation["checks"]:
                    st.caption("No se han definido límites obligatorios.")
                else:
                    st.dataframe(
                        pd.DataFrame(evaluation["checks"]),
                        use_container_width=True,
                        hide_index=True,
                    )

        st.subheader("Alternativas no dominadas")
        st.caption(
            "Frontera preliminar de Pareto: minimizar precio unitario en PEN "
            "y maximizar potencia nominal Pmax. Solo incluye productos con "
            "precio y potencia conocidos y sin incumplimientos en los candidatos. "
            "La frontera no convierte esos valores en datos verificados."
        )
        front_ids = set(pareto_front_capex_vs_power(products, requirements))
        front = [product for product in products if product["product_id"] in front_ids]

        if front:
            cost_weight_percent = st.slider(
                "Prioridad del menor precio de adquisición (%)",
                min_value=0,
                max_value=100,
                value=50,
                step=5,
                help=(
                    "El peso restante se asigna a mayor potencia Pmax. "
                    "0 = priorizar potencia; 100 = priorizar precio."
                ),
                key="pv_cost_weight",
            )
            power_weight_percent = 100 - cost_weight_percent
            ranked_front = rank_pv_pareto_front(
                front,
                front_ids,
                cost_weight_percent=float(cost_weight_percent),
            )
            preferred = ranked_front[0]
            st.success(
                f"Alternativa preferida según estos pesos: {preferred['model']} · "
                f"S/ {preferred['price_pen']:,.2f} · "
                f"{preferred['pmax_w']:g} W"
            )
            st.caption(
                f"Ponderación aplicada: {cost_weight_percent}% menor CAPEX / "
                f"{power_weight_percent}% mayor Pmax. "
                "La preferencia cambia al modificar el control."
            )

            ranking_rows = [
                {
                    "Modelo": item["model"],
                    "Precio (PEN)": item["price_pen"],
                    "Pmax (W)": item["pmax_w"],
                    "PEN/W": round(item["price_per_w"], 4),
                    "Puntuación coste": round(item["cost_score"], 4),
                    "Puntuación potencia": round(item["power_score"], 4),
                    "Puntuación ponderada": round(item["total_score"], 4),
                }
                for item in ranked_front
            ]
            st.dataframe(
                pd.DataFrame(ranking_rows),
                use_container_width=True,
                hide_index=True,
            )
            with st.expander("Cómo se calcula la preferencia"):
                st.latex(
                    r"S = w_c C_{norm} + (1-w_c)P_{norm}"
                )
                st.write(
                    "C_norm premia un precio menor dentro de las alternativas "
                    "no dominadas. P_norm premia una potencia Pmax mayor. "
                    "Ambas métricas se normalizan entre 0 y 1 dentro de la "
                    "frontera actual; los pesos son editables."
                )

            for product in front:
                offer = product.get("offer") or {}
                pmax = product.get("pmax_w")
                price = offer.get("price_pen")
                col1, col2, col3 = st.columns(3)
                col1.metric("Modelo", product.get("model") or "No identificado")
                col2.metric("Precio unitario", f"S/ {price:,.2f}")
                col3.metric(
                    "Precio por watt",
                    f"S/ {price / pmax:.4f}/W" if pmax else "No calculable",
                )
                st.caption(
                    f"Vendedor: {offer.get('seller') or 'No indicado'} · "
                    f"Fecha: {offer.get('price_date') or 'No indicada'} · "
                    f"Disponibilidad: {offer.get('availability') or 'No verificada'}"
                )
        else:
            st.warning(
                "No hay alternativas suficientes para construir la frontera. "
                "Registra el precio unitario en PEN y verifica los requisitos "
                "técnicos de cada producto."
            )

        st.subheader("Administrar productos")
        product_labels = {
            product["product_id"]: (
                f"{product.get('model') or 'Modelo no identificado'} · "
                f"{product.get('source_file')}"
            )
            for product in products
        }
        selected_to_remove = st.selectbox(
            "Producto que deseas retirar de esta comparación",
            list(product_labels),
            format_func=lambda key: product_labels[key],
            key="remove_product_select",
        )
        if st.button("Retirar producto", key="remove_product_button"):
            del st.session_state["comparison_products"][selected_to_remove]
            st.rerun()

st.divider()
st.caption(
    "Esta versión permite comparar módulos FV mediante requisitos explícitos "
    "y precio unitario. No calcula todavía TCO, degradación, rendimiento anual, "
    "ni una recomendación multiobjetivo integral para todas las familias energéticas."
)


with st.sidebar:
    st.divider()
    st.metric("Documentos procesados", len(st.session_state["ingested_documents"]))
    st.metric("Productos en comparación", len(st.session_state["comparison_products"]))
    st.caption(
        "Las comparaciones se mantienen en la sesión. "
        "Exporta el expediente JSON para conservarlo."
    )
