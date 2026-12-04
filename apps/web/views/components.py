from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from energy_engine.datasheet_parser.pdf_reader import PDFReader
from energy_engine.datasheet_parser.generic_attributes import (
    GenericAttributeExtractor,
    model_matches,
)
from energy_engine.catalog.registry import (
    get_attributes,
    get_component_attributes,
    get_component_types,
)


def _parse_attribute(raw_value: str, value_type: str) -> Any:
    value = raw_value.strip()
    if not value:
        return None
    if value_type == "integer":
        return int(float(value.replace(",", ".")))
    if value_type == "number":
        return float(value.replace(",", "."))
    return value


def render_components_page(repository_root: Path) -> None:
    st.header("Componentes externos")
    st.caption(
        "Registra equipos, materiales, protecciones, instrumentación y cargas "
        "que forman parte del sistema. El catálogo define sus atributos y puertos."
    )

    types = get_component_types()
    type_by_id = {item["id"]: item for item in types}
    catalog_col, family_col, attribute_col = st.columns(3)
    catalog_col.metric("Tipos de componente", len(types))
    family_col.metric(
        "Familias",
        len({item["family"] for item in types}),
    )
    attribute_col.metric("Atributos", len(get_attributes()))
    with st.expander("Ver todos los tipos registrados", expanded=False):
        st.dataframe(
            [
                {
                    "Familia": item["family"],
                    "Componente": item["label"],
                    "Puertos": " · ".join(item.get("ports", [])),
                    "Atributos": len(item.get("attribute_ids", [])),
                }
                for item in types
            ],
            use_container_width=True,
            hide_index=True,
        )

    family_labels = {
        "generation": "Generación",
        "conversion": "Conversión",
        "storage": "Almacenamiento",
        "distribution": "Distribución y conexión",
        "protection": "Protección",
        "instrumentation": "Medición e instrumentación",
        "control": "Control y maniobra",
        "load": "Cargas",
        "software": "Modelos y servicios de software",
    }
    family_options = ["Todas"] + [
        family_labels.get(item["id"], item["id"])
        for item in get_families(types)
    ]
    family_filter = st.selectbox(
        "Familia de componentes",
        family_options,
    )
    filtered_types = [
        item for item in types
        if family_filter == "Todas"
        or family_labels.get(item["family"], item["family"]) == family_filter
    ]
    labels = {item["label"]: item["id"] for item in filtered_types}
    selected_label = st.selectbox(
        "Tipo de componente",
        list(labels),
        help="Todos los tipos disponibles están registrados en el catálogo universal.",
    )
    component_type_id = labels[selected_label]
    component_type = type_by_id[component_type_id]
    attributes = get_component_attributes(component_type_id)

    st.info(component_type["description"])
    st.caption(
        "Puertos e interfaces esperados: "
        + " · ".join(component_type.get("ports", []))
    )
    if component_type_id == "mppt_controller":
        st.caption(
            "Para este proyecto, la salida auxiliar de 5 V/200 mA del RJ45 "
            "se registra como dato del puerto; no se utiliza para alimentar "
            "la ESP32 DevKit."
        )
    target_model_default = (
        "XTRA2210N-XDS2" if component_type_id == "mppt_controller" else ""
    )
    target_model_hint = st.text_input(
        "Modelo / MPN exacto para seleccionar la columna",
        value=target_model_default,
        placeholder="Ej. XTRA2210N-XDS2",
        help=(
            "Para NG-DEMO-165 se propone XTRA2210N-XDS2. El datasheet muestra "
            "la columna base XTRA2210N; el parser reconoce esa coincidencia y "
            "mantiene el sufijo de variante en el registro comercial."
        ),
        key=f"external-target-model-v2-{component_type_id}",
    )
    datasheet_upload = st.file_uploader(
        "Datasheet / manual del componente (PDF)",
        type=["pdf"],
        key=f"external-datasheet-{component_type_id}",
        help=(
            "El archivo se adjunta al registro. ESE extrae texto y tablas y aplica "
            "el extractor genérico del catálogo cuando las etiquetas y unidades "
            "son reconocibles. Cada valor sigue siendo un candidato sin verificar."
        ),
    )
    datasheet_record = None
    if datasheet_upload is not None:
        file_bytes = datasheet_upload.getvalue()
        file_hash = hashlib.sha256(file_bytes).hexdigest()
        storage_dir = repository_root / "data" / "inbox" / "external_components"
        storage_dir.mkdir(parents=True, exist_ok=True)
        pdf_path = storage_dir / f"{file_hash}.pdf"
        if not pdf_path.exists():
            pdf_path.write_bytes(file_bytes)
        pages = PDFReader().read(pdf_path)
        table_count = sum(len(page.get("tables", [])) for page in pages)
        generic_extractor = GenericAttributeExtractor()
        detected_model_headers = generic_extractor.find_models(pages)
        if detected_model_headers:
            st.caption(
                "Modelos base encontrados en las tablas: "
                + " · ".join(detected_model_headers)
            )
        if (
            target_model_hint.strip()
            and detected_model_headers
            and not any(
                model_matches(target_model_hint, model)
                for model in detected_model_headers
            )
        ):
            st.warning(
                f"El MPN «{target_model_hint}» no coincide con los encabezados "
                "de modelo detectados. Para tu equipo del proyecto utiliza "
                "XTRA2210N-XDS2; la tabla OEM lo identifica como XTRA 2210N."
            )
        generic_candidates = generic_extractor.extract(
            pages=pages,
            component_type_id=component_type_id,
            source_file=datasheet_upload.name,
            target_model=target_model_hint.strip() or None,
        )
        st.caption(
            f"Adjunto: {datasheet_upload.name} · {len(pages)} páginas · "
            f"{table_count} tablas detectadas · SHA-256 {file_hash[:12]}"
        )
        datasheet_record = {
            "file_name": datasheet_upload.name,
            "sha256": file_hash,
            "stored_path": str(pdf_path.relative_to(repository_root)),
            "page_count": len(pages),
            "table_count": table_count,
            "pages": pages,
            "attribute_candidates": generic_candidates,
        }
        if generic_candidates:
            st.success(
                f"{len(generic_candidates)} candidatos de atributos reconocidos "
                "por las etiquetas del catálogo."
            )
            st.dataframe(
                [
                    {
                        "Atributo": item["label"],
                        "Valor candidato": item["value"],
                        "Unidad": item["unit"],
                        "Página": item["provenance"].get("page_number"),
                        "Estado": "Sin verificar",
                    }
                    for item in generic_candidates
                ],
                use_container_width=True,
                hide_index=True,
            )
        elif table_count:
            if not detected_model_headers:
                st.warning(
                    "Se recuperaron tablas, pero no se localizaron encabezados de "
                    "modelo XTRA. La selección de columna todavía no se puede "
                    "considerar segura."
                )
            else:
                st.warning(
                    "Se detectaron modelos, pero ninguna fila produjo un atributo "
                    "candidato. No rellenes los campos a mano todavía: revisa el "
                    "diagnóstico de tablas para corregir el parser."
                )

        with st.expander(
            "Diagnóstico de extracción · tablas originales recuperadas",
            expanded=not bool(generic_candidates),
        ):
            st.write(
                {
                    "Archivo": datasheet_upload.name,
                    "SHA-256": file_hash,
                    "Páginas": len(pages),
                    "Tablas": table_count,
                    "MPN objetivo": target_model_hint.strip() or "No seleccionado",
                    "Modelos detectados": detected_model_headers,
                    "Candidatos producidos": len(generic_candidates),
                }
            )
            for page in pages:
                for table in page.get("tables", []):
                    st.markdown(
                        f"**Página {page.get('page_number')} · "
                        f"{table.get('table_name', 'Tabla')}**"
                    )
                    st.dataframe(
                        table.get("rows", []),
                        use_container_width=True,
                        hide_index=True,
                    )
                if not page.get("tables") and page.get("text"):
                    with st.expander(
                        f"Texto extraído de página {page.get('page_number')}",
                        expanded=False,
                    ):
                        st.text(page["text"][:6000])

    existing_candidates = (
        (datasheet_record or {}).get("attribute_candidates", [])
    )
    candidates_by_attribute: dict[str, list[dict[str, Any]]] = {}
    for candidate in existing_candidates:
        candidates_by_attribute.setdefault(candidate["attribute_id"], []).append(candidate)

    ambiguous_attributes = [
        attribute_id
        for attribute_id, matches in candidates_by_attribute.items()
        if len(matches) > 1
        and len({
            (str(item.get("value")), str(item.get("unit")))
            for item in matches
        }) > 1
    ]
    if ambiguous_attributes:
        st.warning(
            "Hay atributos con varios valores/condiciones. No se preseleccionan "
            "automáticamente: " + ", ".join(ambiguous_attributes)
        )

    unambiguous_candidates = {
        attribute_id: matches[0]
        for attribute_id, matches in candidates_by_attribute.items()
        if matches
        and len({
            (str(item.get("value")), str(item.get("unit")))
            for item in matches
        }) == 1
    }

    with st.form(f"external-component-form-{component_type_id}"):
        st.markdown("**Identificación comercial**")
        c1, c2, c3 = st.columns(3)
        is_epever_xtra_datasheet = bool(
            datasheet_upload is not None
            and "epever" in datasheet_upload.name.casefold()
            and "xtra" in datasheet_upload.name.casefold()
        )
        manufacturer = c1.text_input(
            "Fabricante",
            value="EPEVER" if is_epever_xtra_datasheet else "",
        )
        brand = c2.text_input(
            "Marca",
            value="EPEVER" if is_epever_xtra_datasheet else "",
        )
        model = c3.text_input(
            "Modelo / MPN",
            value=target_model_hint.strip(),
        )
        c4, c5 = st.columns(2)
        supplier = c4.text_input("Proveedor / distribuidor")
        quantity = c5.number_input("Cantidad", min_value=1, value=1, step=1)

        st.markdown("**Fuente técnica y oferta**")
        s1, s2, s3 = st.columns(3)
        source_reference_default = (
            "https://www.epever.com/upload/file/1811/EPEVER-Datasheet-XTRA.pdf"
            if is_epever_xtra_datasheet
            else datasheet_upload.name if datasheet_upload is not None else ""
        )
        source_reference = s1.text_input(
            "Datasheet / URL / documento",
            value=source_reference_default,
        )
        source_revision = s2.text_input("Revisión del documento")
        price_pen = s3.number_input("Precio unitario (PEN)", min_value=0.0, value=0.0, step=10.0)
        p1, p2 = st.columns(2)
        price_date = p1.date_input("Fecha del precio", value=date.today())
        price_basis = p2.selectbox(
            "Base del precio",
            ["No especificada", "Precio publicado", "Cotización formal", "Incluye IGV", "Incluye IGV y flete"],
        )
        port_connections = st.text_input(
            "Conexiones reales de los puertos",
            placeholder="Ej. PV1+/PV1-, BAT+/BAT-, RS485 A/B",
        )

        st.markdown("**Atributos técnicos del componente**")
        st.caption(
            "Introduce solo valores respaldados por una fuente o medición. "
            "Los campos vacíos quedan como UNKNOWN; no se convierten en cero."
        )
        attribute_inputs: dict[str, tuple[str, str]] = {}
        attribute_groups = {
            "Eléctricos y potencia": {
                "power", "voltage", "current", "apparent_power",
                "frequency", "dimensionless", "capacity", "energy",
                "temperature_coefficient",
            },
            "Operación y ambiente": {
                "temperature", "irradiance", "velocity", "volumetric_flow",
                "density", "acceleration", "rate",
            },
            "Físicos e interfaces": {
                "length", "area", "mass", "resistivity",
                "resistance_per_length", "interface", "classification",
                "count",
            },
            "Medición y comunicación": {
                "mixed", "source", "identifier", "datetime",
            },
            "Economía y ciclo de vida": {
                "currency", "currency_per_time", "currency_per_volume",
                "currency_per_energy", "time",
            },
        }
        grouped_attributes: dict[str, list[dict[str, Any]]] = {
            name: [] for name in attribute_groups
        }
        for attribute in attributes:
            dimension = attribute.get("dimension")
            destination = next(
                (
                    group_name
                    for group_name, dimensions in attribute_groups.items()
                    if dimension in dimensions
                ),
                "Medición y comunicación",
            )
            grouped_attributes[destination].append(attribute)

        for group_index, (group_name, group_attributes) in enumerate(
            grouped_attributes.items()
        ):
            if not group_attributes:
                continue
            with st.expander(
                f"{group_name} · {len(group_attributes)} atributos",
                expanded=(group_index == 0),
            ):
                for start in range(0, len(group_attributes), 2):
                    row_attributes = group_attributes[start:start + 2]
                    columns = st.columns(2)
                    for column, attribute in zip(columns, row_attributes):
                        key = attribute["id"]
                        unit = attribute.get("unit", "—")
                        label = f"{attribute['label']} ({unit})"
                        unique_candidate = unambiguous_candidates.get(key)
                        initial_value = (
                            str(unique_candidate.get("value"))
                            if unique_candidate is not None
                            else ""
                        )
                        initial_page = (
                            str(unique_candidate.get("provenance", {}).get("page_number", ""))
                            if unique_candidate is not None
                            else ""
                        )
                        raw_value = column.text_input(
                            label,
                            value=initial_value,
                            key=f"external-{component_type_id}-{key}",
                            placeholder="No informado",
                            help=attribute.get("description", ""),
                        )
                        page = column.text_input(
                            f"Página / sección · {attribute['label']}",
                            value=initial_page,
                            key=f"external-{component_type_id}-{key}-page",
                            placeholder="Ej. pág. 4, tabla 2",
                        )
                        attribute_inputs[key] = (raw_value, page)

        submitted = st.form_submit_button(
            "Registrar componente",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        if not manufacturer.strip() or not model.strip():
            st.error("Fabricante y modelo/MPN son obligatorios para identificar el componente.")
        else:
            component_hash = hashlib.sha256(
                f"{component_type_id}|{manufacturer.strip()}|{model.strip()}".encode("utf-8")
            ).hexdigest()[:16]
            component_id = f"{component_type_id}:{component_hash}"
            values: dict[str, dict[str, Any]] = {}
            parse_errors: list[str] = []

            for attribute in attributes:
                attribute_id = attribute["id"]
                raw_value, page = attribute_inputs[attribute_id]
                try:
                    parsed_value = _parse_attribute(raw_value, attribute["value_type"])
                except (TypeError, ValueError):
                    parsed_value = None
                    parse_errors.append(attribute["label"])

                values[attribute_id] = {
                    "label": attribute["label"],
                    "value": parsed_value,
                    "original_value": raw_value.strip() or None,
                    "unit": attribute.get("unit"),
                    "dimension": attribute.get("dimension"),
                    "verification_status": (
                        "UNVERIFIED_CANDIDATE"
                        if (
                            parsed_value is not None
                            and attribute_id in unambiguous_candidates
                            and str(parsed_value)
                            == str(unambiguous_candidates[attribute_id].get("value"))
                        )
                        else ("UNVERIFIED_MANUAL" if parsed_value is not None else "UNKNOWN")
                    ),
                    "source_reference": (
                        source_reference.strip()
                        or ((datasheet_record or {}).get("file_name"))
                        or None
                    ),
                    "source_revision": source_revision.strip() or None,
                    "page_or_section": page.strip() or None,
                    "evidence_text": (
                        unambiguous_candidates[attribute_id].get("evidence_text")
                        if attribute_id in unambiguous_candidates
                        else None
                    ),
                    "provenance": (
                        unambiguous_candidates[attribute_id].get("provenance")
                        if attribute_id in unambiguous_candidates
                        else {
                            "source_reference": (
                        source_reference.strip()
                        or ((datasheet_record or {}).get("file_name"))
                        or None
                    ),
                            "page_or_section": page.strip() or None,
                            "extraction_method": "manual_entry",
                        }
                    ),
                }

            if parse_errors:
                st.error(
                    "Corrige los valores no numéricos de estos atributos: "
                    + ", ".join(parse_errors)
                )
            else:
                record = {
                    "component_id": component_id,
                    "component_type_id": component_type_id,
                    "component_type": component_type["label"],
                    "family": component_type["family"],
                    "manufacturer": manufacturer.strip(),
                    "brand": brand.strip() or None,
                    "model": model.strip(),
                    "supplier": supplier.strip() or None,
                    "quantity": int(quantity),
                    "source_reference": source_reference.strip() or None,
                    "source_revision": source_revision.strip() or None,
                    "datasheet": datasheet_record,
                    "price_pen": float(price_pen) if price_pen > 0 else None,
                    "price_date": price_date.isoformat(),
                    "price_basis": price_basis,
                    "port_definitions": component_type.get("ports", []),
                    "port_connections": port_connections.strip() or None,
                    "attributes": values,
                    "record_status": "REGISTERED_UNVERIFIED",
                }
                st.session_state["external_components"][component_id] = record
                st.success(f"{manufacturer} {model} registrado en el inventario de esta sesión.")

    st.divider()
    st.subheader("Inventario de componentes")
    inventory = list(st.session_state["external_components"].values())
    if not inventory:
        st.caption("Aún no hay equipos externos registrados.")
    else:
        summary = pd.DataFrame(
            [
                {
                    "Familia": family_labels.get(item["family"], item["family"]),
                    "Tipo": item["component_type"],
                    "Fabricante": item["manufacturer"],
                    "Modelo / MPN": item["model"],
                    "Cantidad": item["quantity"],
                    "Precio (PEN)": item["price_pen"],
                    "Atributos definidos": sum(
                        value.get("value") is not None
                        for value in item.get("attributes", {}).values()
                    ),
                }
                for item in inventory
            ]
        )
        st.dataframe(summary, use_container_width=True, hide_index=True)

        selected_id = st.selectbox(
            "Consultar ficha registrada",
            [item["component_id"] for item in inventory],
            format_func=lambda value: next(
                f"{item['manufacturer']} · {item['model']}"
                for item in inventory if item["component_id"] == value
            ),
        )
        selected = st.session_state["external_components"][selected_id]
        with st.expander("Ficha técnica registrada", expanded=True):
            st.write(
                {
                    "Tipo": selected["component_type"],
                    "Familia": family_labels.get(selected["family"], selected["family"]),
                    "Fabricante": selected["manufacturer"],
                    "Marca": selected["brand"],
                    "Modelo": selected["model"],
                    "Fuente": selected["source_reference"],
                    "Revisión": selected["source_revision"],
                    "Datasheet adjunto": (
                        (selected.get("datasheet") or {}).get("file_name")
                    ),
                    "Puertos": selected["port_connections"],
                    "Estado": selected["record_status"],
                }
            )
            detail_rows = [
                {
                    "Atributo": value.get("label") or attribute_id,
                    "Valor": value.get("original_value") or "UNKNOWN",
                    "Unidad": value.get("unit"),
                    "Página / sección": value.get("page_or_section") or "—",
                    "Estado": value.get("verification_status"),
                }
                for attribute_id, value in selected["attributes"].items()
            ]
            st.dataframe(detail_rows, use_container_width=True, hide_index=True)
            attached = selected.get("datasheet")
            if attached:
                with st.expander("Contenido tabular del datasheet", expanded=False):
                    for page in attached.get("pages", []):
                        st.markdown(f"**Página {page['page_number']}**")
                        for table in page.get("tables", []):
                            st.dataframe(
                                table.get("rows", []),
                                use_container_width=True,
                                hide_index=True,
                            )

        json_data = json.dumps(inventory, ensure_ascii=False, indent=2)
        st.download_button(
            "Exportar inventario JSON",
            data=json_data,
            file_name="energy-systems-engine-component-inventory.json",
            mime="application/json",
        )
        if st.button("Retirar componente seleccionado"):
            del st.session_state["external_components"][selected_id]
            st.rerun()


def get_families(types: list[dict[str, Any]]) -> list[dict[str, str]]:
    seen: set[str] = set()
    result: list[dict[str, str]] = []
    for item in types:
        family = item.get("family")
        if family and family not in seen:
            seen.add(family)
            result.append({"id": family})
    return result
