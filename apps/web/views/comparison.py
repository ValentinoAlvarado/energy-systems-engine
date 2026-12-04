from __future__ import annotations

import pandas as pd
import streamlit as st

from energy_engine.catalog.registry import get_attribute
from energy_engine.selection.pv_selection import (
    build_pv_comparison_rows,
    evaluate_pv_requirements,
    pareto_front_capex_vs_power,
    rank_pv_pareto_front,
)


def render_comparison_page() -> None:
    st.header("Comparación")
    pv_products = list(st.session_state["comparison_products"].values())
    external_components = list(st.session_state["external_components"].values())

    pv_tab, external_tab = st.tabs(["Módulos fotovoltaicos", "Otros componentes"])

    with pv_tab:
        if not pv_products:
            st.info("Registra módulos FV desde Productos para compararlos.")
        else:
            requirements = st.session_state.get(
                "pv_requirements",
                {
                    "minimum_pmax_w": None,
                    "maximum_voc_v": None,
                    "maximum_isc_a": None,
                    "minimum_system_voltage_rating_v": None,
                    "maximum_mass_kg": None,
                },
            )
            rows = build_pv_comparison_rows(pv_products, requirements)
            frame = pd.DataFrame(rows)
            st.dataframe(frame, use_container_width=True, hide_index=True)
            st.download_button(
                "Exportar CSV de comparación",
                frame.to_csv(index=False).encode("utf-8-sig"),
                file_name="ese-pv-comparison.csv",
                mime="text/csv",
            )

            st.subheader("Restricciones del proyecto")
            st.caption(
                "Se evalúa cada límite por módulo. Los resultados de candidatos "
                "documentales no se presentan como aprobación técnica."
            )
            with st.expander("Configurar requisitos", expanded=False):
                current = requirements.copy()
                c1, c2 = st.columns(2)
                minimum_pmax = c1.number_input(
                    "Pmax mínima por módulo (W)",
                    min_value=0.0,
                    value=float(current.get("minimum_pmax_w") or 0.0),
                )
                maximum_voc = c2.number_input(
                    "Voc máxima por módulo (V)",
                    min_value=0.0,
                    value=float(current.get("maximum_voc_v") or 0.0),
                )
                c3, c4 = st.columns(2)
                maximum_isc = c3.number_input(
                    "Isc máxima por módulo (A)",
                    min_value=0.0,
                    value=float(current.get("maximum_isc_a") or 0.0),
                )
                maximum_mass = c4.number_input(
                    "Masa máxima por módulo (kg)",
                    min_value=0.0,
                    value=float(current.get("maximum_mass_kg") or 0.0),
                )
                minimum_rating = st.number_input(
                    "Tensión máxima de sistema que debe soportar el módulo (V)",
                    min_value=0.0,
                    value=float(
                        current.get("minimum_system_voltage_rating_v") or 0.0
                    ),
                    help=(
                        "Compara contra el rating del módulo, no contra Voc. "
                        "No sustituye el cálculo de strings en frío."
                    ),
                )
                if st.button("Aplicar requisitos", type="primary"):
                    st.session_state["pv_requirements"] = {
                        "minimum_pmax_w": minimum_pmax or None,
                        "maximum_voc_v": maximum_voc or None,
                        "maximum_isc_a": maximum_isc or None,
                        "maximum_mass_kg": maximum_mass or None,
                        "minimum_system_voltage_rating_v": minimum_rating or None,
                    }
                    st.rerun()

            st.subheader("Evaluación")
            check_rows = []
            for product in pv_products:
                result = evaluate_pv_requirements(product, requirements)
                for check in result["checks"]:
                    check_rows.append(
                        {
                            "Modelo": product.get("model"),
                            "Requisito": check["requirement"],
                            "Valor": check["actual"],
                            "Límite": check["limit"],
                            "Resultado": check["status"],
                        }
                    )
            if check_rows:
                st.dataframe(
                    check_rows,
                    use_container_width=True,
                    hide_index=True,
                )

            st.subheader("Alternativas no dominadas")
            st.caption(
                "Frontera preliminar con dos objetivos: menor precio unitario y "
                "mayor Pmax. No representa TCO ni vida útil."
            )
            front_ids = set(pareto_front_capex_vs_power(pv_products, requirements))
            front = [
                item for item in pv_products
                if item["product_id"] in front_ids
            ]
            if front:
                cost_weight = st.slider(
                    "Peso del menor precio (%)",
                    min_value=0,
                    max_value=100,
                    value=50,
                    step=5,
                )
                ranking = rank_pv_pareto_front(
                    front,
                    front_ids,
                    cost_weight_percent=float(cost_weight),
                )
                preferred = ranking[0]
                st.success(
                    f"Preferida con estos pesos: {preferred['model']} · "
                    f"S/ {preferred['price_pen']:,.2f} · "
                    f"{preferred['pmax_w']:g} W"
                )
                st.dataframe(
                    [
                        {
                            "Modelo": item["model"],
                            "Precio (PEN)": item["price_pen"],
                            "Pmax (W)": item["pmax_w"],
                            "PEN/W": round(item["price_per_w"], 4),
                            "Puntuación ponderada": round(item["total_score"], 4),
                        }
                        for item in ranking
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.caption(
                    "Registra un precio por producto para calcular la frontera "
                    "de alternativas no dominadas."
                )

    with external_tab:
        if not external_components:
            st.info("Registra equipos externos desde Componentes.")
        else:
            type_ids = sorted({item["component_type_id"] for item in external_components})
            type_labels = {
                item["component_type_id"]: item["component_type"]
                for item in external_components
            }
            selected_type = st.selectbox(
                "Tipo de componente",
                type_ids,
                format_func=lambda value: type_labels[value],
            )
            same_type = [
                item for item in external_components
                if item["component_type_id"] == selected_type
            ]
            attribute_ids = sorted(
                {
                    attribute_id
                    for item in same_type
                    for attribute_id in item.get("attributes", {})
                }
            )
            comparison_rows = []
            for item in same_type:
                row = {
                    "Fabricante": item["manufacturer"],
                    "Modelo / MPN": item["model"],
                    "Precio (PEN)": item.get("price_pen"),
                    "Cantidad": item.get("quantity"),
                }
                for attribute_id in attribute_ids:
                    value = item["attributes"].get(attribute_id, {})
                    attribute_definition = get_attribute(attribute_id) or {}
                    column_label = (
                        f"{attribute_definition.get('label', attribute_id)} "
                        f"({attribute_definition.get('unit', '—')})"
                    )
                    row[column_label] = value.get("original_value") or "UNKNOWN"
                comparison_rows.append(row)

            st.dataframe(
                comparison_rows,
                use_container_width=True,
                hide_index=True,
            )
            st.info(
                "La comparación tabular de componentes externos ya está disponible. "
                "Las reglas de compatibilidad y recomendación multiobjetivo por "
                "familia se implementarán después de cerrar sus reglas físicas y puertos."
            )
