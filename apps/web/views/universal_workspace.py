from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any

import pandas as pd
import streamlit as st

from energy_engine.compatibility.universal import evaluate_connection
from energy_engine.datasheet_parser.universal_reader import read_universal_document
from energy_engine.selection.universal_requirements import evaluate_requirement
from energy_engine.physics.pv.variable_catalog import filter_datasheet_candidates
from energy_engine.catalog.registry import get_component_types
from energy_engine.domain.models.connectivity import ConnectivityProfile


def _initialise() -> None:
    defaults: dict[str, Any] = {
        "ese_project": {
            "project_id": str(uuid.uuid4()),
            "name": "Nuevo sistema energético",
            "description": "",
            "topology": "",
            "country": "",
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
        "ese_components": {},
        "ese_connections": [],
        "ese_requirements": [],
        "ese_documents": {},
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _components() -> dict[str, dict[str, Any]]:
    _initialise()
    return st.session_state["ese_components"]


def _component_label(component: dict[str, Any]) -> str:
    manufacturer = component.get("manufacturer") or "Fabricante no especificado"
    model = component.get("model") or "Modelo no especificado"
    return f"{manufacturer} · {model} [{component.get('category', 'Sin categoría')}]"


def _parse_optional_float(value: str | float | int | None) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    number = float(str(value).strip().replace(",", "."))
    return number


def _parse_value(raw: str) -> float | str | None:
    token = raw.strip()
    if not token:
        return None
    try:
        return float(token.replace(",", "."))
    except ValueError:
        return token


def _add_component_record(record: dict[str, Any]) -> None:
    _components()[record["component_id"]] = record


def render_project_page() -> None:
    _initialise()
    project = st.session_state["ese_project"]
    st.header("Proyecto solar y requisitos del sistema")
    st.caption("Define el sistema fotovoltaico: aislado, conectado a red o híbrido. La marca no limita el catálogo.")
    with st.form("ese-project-form"):
        name = st.text_input("Nombre del proyecto", value=project.get("name", ""))
        c1, c2 = st.columns(2)
        country = c1.text_input("País / jurisdicción", value=project.get("country", ""))
        topology = c2.text_input(
            "Topología declarada",
            value=project.get("topology", ""),
            placeholder="Ej. aislado, conectado a red, híbrido, microrred, proceso industrial…",
        )
        description = st.text_area("Descripción y objetivo de diseño", value=project.get("description", ""), height=120)
        submitted = st.form_submit_button("Guardar configuración del proyecto", type="primary")
    if submitted:
        project.update({"name": name.strip() or "Proyecto sin nombre", "country": country.strip(),
                        "topology": topology.strip(), "description": description.strip()})
        st.session_state["ese_project"] = project
        st.success("Configuración del proyecto guardada en esta sesión.")
    c1, c2, c3 = st.columns(3)
    c1.metric("Equipos registrados", len(_components()))
    c2.metric("Conexiones", len(st.session_state["ese_connections"]))
    c3.metric("Documentos técnicos", len(st.session_state["ese_documents"]))
    st.info("La topología es texto libre en esta etapa. La validación física se realiza sobre los puertos y conexiones registrados, no por el nombre de la topología.")


def render_documents_page() -> None:
    _initialise()
    st.header("Documentación técnica solar")
    st.caption("Incorpora datasheets y manuales de equipos solares. Solo se ofrecen para asignación los parámetros vinculados a entradas de ecuaciones FV/eléctricas; los valores siguen siendo candidatos hasta verificar modelo, condición y evidencia.")
    uploads = st.file_uploader(
        "Datasheets, manuales, normas y registros de ensayo",
        type=["pdf", "docx", "xlsx", "xlsm", "csv", "txt", "md"],
        accept_multiple_files=True,
        key="ese_universal_docs",
    )
    if uploads:
        for uploaded in uploads:
            try:
                result = read_universal_document(uploaded.name, uploaded.getvalue())
                st.session_state["ese_documents"][result["document_id"]] = result
                st.success(f"{uploaded.name}: evidencia extraída ({result['extraction_status']}).")
            except Exception as exc:
                st.error(f"{uploaded.name}: {type(exc).__name__}: {exc}")

    documents = list(st.session_state["ese_documents"].values())
    components = _components()
    st.metric("Documentos de la sesión", len(documents))

    for document in documents:
        document_id = document["document_id"]
        with st.expander(f"{document['file_name']} · {document['file_format']} · {document['sha256'][:12]}"):
            st.write({
                "SHA-256": document["sha256"],
                "Bytes": document["byte_size"],
                "Estado de extracción": document["extraction_status"],
                "Candidatos numéricos": document.get("candidate_count", 0),
                "Mapeo semántico": document["semantic_mapping"],
                "Verificación": document["verification_status"],
                "Advertencias": document["warnings"],
            })
            all_candidates = document.get("attribute_candidates", [])
            candidates = filter_datasheet_candidates(all_candidates)
            excluded_candidates = len(all_candidates) - len(candidates)
            if excluded_candidates:
                st.caption(
                    f"{excluded_candidates} candidatos no vinculados a entradas de ecuaciones solares "
                    "se conservan en la evidencia original, pero no se ofrecen para asignación técnica."
                )
            if candidates:
                headers = sorted({
                    str(item.get("model_header")).strip()
                    for item in candidates
                    if item.get("model_header") and str(item.get("model_header")).strip()
                })
                header_filter_options = ["Todas las columnas", "Sin encabezado"] + headers
                selected_header = st.selectbox(
                    "Variante / columna de modelo",
                    header_filter_options,
                    key=f"ese-doc-header-{document_id}",
                    help="Selecciona una columna cuando la tabla contiene varias variantes. No se deben mezclar atributos de modelos diferentes.",
                )
                if selected_header == "Todas las columnas":
                    visible_candidates = list(enumerate(candidates))
                    if len(headers) > 1:
                        st.warning("Este documento contiene varias columnas de modelo. Selecciona una variante antes de asignar parámetros a un equipo.")
                elif selected_header == "Sin encabezado":
                    visible_candidates = [
                        (index, item) for index, item in enumerate(candidates)
                        if not item.get("model_header")
                    ]
                else:
                    visible_candidates = [
                        (index, item) for index, item in enumerate(candidates)
                        if str(item.get("model_header", "")).strip() == selected_header
                    ]

                st.markdown("**Parámetros detectados (candidatos sin verificar)**")
                st.dataframe(
                    [
                        {
                            "Etiqueta original": item["label_original"],
                            "Atributo canónico sugerido": item.get("attribute_id") or "Sin mapear",
                            "Valor": item["value"],
                            "Unidad original": item.get("unit_original"),
                            "Valor normalizado": item.get("value_si"),
                            "Unidad SI": item.get("unit_si"),
                            "Modelo/columna": item.get("model_header"),
                            "Ubicación": item["location"],
                            "Estado": item["verification_status"],
                        }
                        for _, item in visible_candidates
                    ],
                    width="stretch",
                    hide_index=True,
                )
                st.warning("La detección de etiqueta/valor/unidad es una sugerencia. Confirma el modelo exacto, condición de operación, significado físico y evidencia antes de marcar un dato como verificado.")

                if components and visible_candidates:
                    st.markdown("**Asignar un candidato a un componente del proyecto**")
                    component_ids = list(components)
                    selected_component_id = st.selectbox(
                        "Equipo de destino",
                        component_ids,
                        format_func=lambda value: _component_label(components[value]),
                        key=f"ese-doc-component-{document_id}",
                    )
                    component_type_id = components[selected_component_id].get("component_type_id")
                    if component_type_id:
                        compatible_candidates = filter_datasheet_candidates(
                            [item for _, item in visible_candidates],
                            component_type_id=component_type_id,
                        )
                        allowed = {
                            (
                                item.get("attribute_id"),
                                item.get("label_original"),
                                str(item.get("value")),
                                item.get("location"),
                                item.get("column_index"),
                                item.get("model_header"),
                            )
                            for item in compatible_candidates
                        }
                        visible_candidates = [
                            (index, item) for index, item in visible_candidates
                            if (
                                item.get("attribute_id"),
                                item.get("label_original"),
                                str(item.get("value")),
                                item.get("location"),
                                item.get("column_index"),
                                item.get("model_header"),
                            ) in allowed
                        ]
                        if not visible_candidates:
                            st.info("Este documento no contiene candidatos vinculados a ecuaciones para el tipo técnico seleccionado.")
                    else:
                        st.warning("El componente es personalizado y no tiene tipo técnico base; revisa manualmente que cada atributo corresponda a ese equipo.")
                    if visible_candidates:
                        candidate_indices = [index for index, _ in visible_candidates]
                        candidate_index = st.selectbox(
                            "Parámetro candidato",
                            candidate_indices,
                            format_func=lambda value: (
                                f"{value + 1}. {candidates[value]['label_original']} = "
                                f"{candidates[value]['value']} {candidates[value].get('unit_original') or ''} "
                                f"· {candidates[value]['location']} "
                                f"· {candidates[value].get('model_header') or 'sin variante'}"
                            ),
                            key=f"ese-doc-candidate-{document_id}",
                        )
                        candidate = candidates[candidate_index]
                        suggested_name = (
                            candidate.get("attribute_id")
                            or re.sub(r"[^a-z0-9]+", "_", candidate["label_original"].casefold()).strip("_")
                        )
                        if selected_header == "Todas las columnas" and len(headers) > 1:
                            st.error("No se permite asignar un candidato mientras se muestran todas las variantes. Selecciona una columna de modelo.")
                        else:
                            with st.form(f"ese-assign-candidate-{document_id}-{candidate_index}-{selected_component_id}"):
                                canonical_name = st.text_input(
                                    "Nombre del atributo en el componente",
                                    value=suggested_name,
                                )
                                reviewed = st.checkbox(
                                    "He revisado el documento original, la variante, la condición y la evidencia de este valor.",
                                    value=False,
                                )
                                assigned = st.form_submit_button("Asignar parámetro al componente", type="primary")
                            if assigned:
                                if not canonical_name.strip():
                                    st.error("El nombre del atributo no puede estar vacío.")
                                else:
                                    target_component = components[selected_component_id]
                                    candidate_ref = f"{document_id}:{candidate_index}"
                                    already_added = any(
                                        item.get("candidate_ref") == candidate_ref
                                        for item in target_component.get("attributes", [])
                                    )
                                    if already_added:
                                        st.warning("Este candidato ya está asignado a ese componente.")
                                    else:
                                        use_si = candidate.get("value_si") is not None and candidate.get("unit_si") is not None
                                        target_component.setdefault("attributes", []).append({
                                            "name": canonical_name.strip(),
                                            "value": candidate["value_si"] if use_si else candidate["value"],
                                            "original_value": candidate["value"],
                                            "original_unit": candidate.get("unit_original"),
                                            "unit": candidate.get("unit_si") if use_si else candidate.get("unit_original"),
                                            "condition": None,
                                            "model_header": candidate.get("model_header"),
                                            "verification_status": "VERIFIED_FROM_SOURCE" if reviewed else "UNVERIFIED_CANDIDATE",
                                            "candidate_ref": candidate_ref,
                                            "provenance": {
                                                "document_id": document_id,
                                                "file_name": document["file_name"],
                                                "sha256": document["sha256"],
                                                "location": candidate["location"],
                                                "row_index": candidate.get("row_index"),
                                                "column_index": candidate.get("column_index"),
                                                "model_header": candidate.get("model_header"),
                                                "evidence_text": candidate.get("evidence_text"),
                                                "extraction_method": "universal_document_candidate",
                                                "reviewed_by_user": bool(reviewed),
                                            },
                                        })
                                        target_component.setdefault("document_ids", [])
                                        if document_id not in target_component["document_ids"]:
                                            target_component["document_ids"].append(document_id)
                                        st.success(
                                            "Parámetro asignado. Estado: "
                                            + ("VERIFIED_FROM_SOURCE" if reviewed else "UNVERIFIED_CANDIDATE")
                                        )
                                        st.rerun()
                elif not components:
                    st.info("Registra primero un equipo en Catálogo universal para asignarle parámetros documentales.")

            for record in document["records"]:
                st.markdown(f"**{record['location']}**")
                if record.get("text"):
                    st.text(record["text"][:8000])
                for table in record.get("tables", []):
                    st.dataframe(table.get("rows", []), width="stretch", hide_index=True)

    if documents:
        payload = json.dumps(documents, ensure_ascii=False, indent=2)
        st.download_button("Exportar registro documental JSON", payload, "ese-document-register.json", "application/json")


def render_universal_catalog_page() -> None:
    _initialise()
    st.header("Catálogo de componentes solares")
    st.caption("Registra cualquier equipo, componente, material o subsistema. Categoría, marca, modelo, atributos y tipos de puerto son extensibles y no dependen de listas de fabricantes.")
    components = _components()
    tabs = st.tabs(["Registrar equipo", "Atributos", "Puertos e interfaces", "Conectividad IoT nativa", "Inventario"])
    component_types = get_component_types()
    component_type_options = {"Tipo personalizado": None} | {
        item["label"]: item["id"] for item in component_types
    }

    with tabs[0]:
        with st.form("ese-create-component"):
            c1, c2, c3 = st.columns(3)
            category = c1.text_input("Categoría *", placeholder="Ej. módulo FV, MPPT, batería, inversor, cable, fusible…")
            manufacturer = c2.text_input("Fabricante", placeholder="Opcional")
            model = c3.text_input("Modelo / referencia", placeholder="Opcional")
            component_type_label = st.selectbox(
                "Tipo técnico base para filtrar parámetros de datasheet",
                list(component_type_options),
                help="El tipo técnico restringe qué parámetros de ecuación pueden asignarse a este equipo. Usa Tipo personalizado si el componente no figura en el catálogo.",
            )
            component_type_id = component_type_options[component_type_label]
            c4, c5, c6 = st.columns(3)
            technology = c4.text_input("Tecnología", placeholder="Ej. LiFePO4, PMSG, síncrona, alcalina…")
            quantity = c5.number_input("Cantidad", min_value=1, value=1, step=1)
            cost = c6.text_input("Coste unitario", placeholder="Valor y moneda")
            description = st.text_area("Descripción / función", height=90)
            create = st.form_submit_button("Registrar componente", type="primary")
        if create:
            if not category.strip():
                st.error("La categoría es obligatoria; puede ser cualquier categoría nueva.")
            else:
                component_id = str(uuid.uuid4())
                record = {
                    "component_id": component_id,
                    "category": category.strip(),
                    "component_type_id": component_type_id,
                    "technology": technology.strip() or None,
                    "manufacturer": manufacturer.strip() or None,
                    "model": model.strip() or None,
                    "quantity": int(quantity),
                    "cost": cost.strip() or None,
                    "description": description.strip(),
                    "attributes": [],
                    "ports": [],
                    "connectivity_profiles": [],
                    "document_ids": [],
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "record_status": "REGISTERED_UNVERIFIED",
                }
                _add_component_record(record)
                st.success(f"Equipo registrado: {component_id}")

    options = list(components)
    labels = {key: _component_label(value) for key, value in components.items()}
    with tabs[1]:
        if not options:
            st.info("Registra primero un equipo.")
        else:
            selected_id = st.selectbox("Equipo", options, format_func=lambda value: labels[value], key="ese-attr-component")
            with st.form("ese-add-attribute"):
                a1, a2, a3 = st.columns(3)
                attr_name = a1.text_input("Nombre canónico del atributo *", placeholder="Ej. rated_power, max_discharge_current")
                raw_value = a2.text_input("Valor", placeholder="Vacío = desconocido")
                unit = a3.text_input("Unidad", placeholder="W, V, A, kg, Hz…")
                condition = st.text_input("Condición de operación / referencia", placeholder="Ej. STC, 25 °C, plena carga…")
                verification = st.selectbox("Estado de verificación", ["UNVERIFIED_CANDIDATE", "VERIFIED_FROM_SOURCE", "VERIFIED_EXPERIMENTALLY", "USER_DECLARED"])
                s1, s2, s3 = st.columns(3)
                source = s1.text_input("Documento / URL / ensayo")
                revision = s2.text_input("Revisión")
                page = s3.text_input("Página / sección / tabla")
                evidence = st.text_area("Fragmento de evidencia", height=70)
                add_attr = st.form_submit_button("Añadir atributo")
            if add_attr:
                if not attr_name.strip():
                    st.error("El nombre del atributo es obligatorio.")
                elif verification == "VERIFIED_FROM_SOURCE" and not (
                    source.strip() and page.strip() and evidence.strip()
                ):
                    st.error("Para verificar un atributo por fuente OEM, indica documento/URL, página o sección y fragmento de evidencia.")
                elif verification == "VERIFIED_EXPERIMENTALLY" and not (
                    source.strip() and evidence.strip()
                ):
                    st.error("Para verificar un atributo experimentalmente, indica el informe/ensayo y su evidencia.")
                else:
                    components[selected_id]["attributes"].append({
                        "name": attr_name.strip(),
                        "value": _parse_value(raw_value),
                        "original_value": raw_value.strip() or None,
                        "unit": unit.strip() or None,
                        "condition": condition.strip() or None,
                        "verification_status": verification,
                        "provenance": {"source": source.strip() or None, "revision": revision.strip() or None,
                                       "page_or_section": page.strip() or None, "evidence": evidence.strip() or None},
                    })
                    st.success("Atributo añadido. Los valores no verificados no cerrarán requisitos críticos.")
            st.dataframe(components[selected_id]["attributes"], width="stretch", hide_index=True)

    with tabs[2]:
        if not options:
            st.info("Registra primero un equipo.")
        else:
            selected_id = st.selectbox("Equipo", options, format_func=lambda value: labels[value], key="ese-port-component")
            with st.form("ese-add-port"):
                p1, p2, p3 = st.columns(3)
                port_name = p1.text_input("Nombre del puerto *", placeholder="Ej. PV input, AC output, fuel inlet")
                medium = p2.text_input("Medio físico", placeholder="dc_power, ac_power, communication, fluid_flow…")
                signal = p3.text_input("Tipo de señal / conexión", placeholder="DC+, 3-phase AC, Modbus RTU…")
                direction = st.selectbox("Dirección", ["input", "output", "bidirectional", "unknown"])
                p4, p5, p6, p7 = st.columns(4)
                voltage_min = p4.text_input("Tensión mín. (V)")
                voltage_max = p5.text_input("Tensión máx. (V)")
                current_max = p6.text_input("Corriente máx. (A)")
                power_max = p7.text_input("Potencia máx. (W)")
                p8, p9, p10 = st.columns(3)
                frequency_min = p8.text_input("Frecuencia mín. (Hz)")
                frequency_max = p9.text_input("Frecuencia máx. (Hz)")
                phases = p10.text_input("N.º de fases")
                p11, p12, p13 = st.columns(3)
                polarity = p11.text_input("Polaridad")
                physical_layer = p12.text_input("Capa física")
                protocol = p13.text_input("Protocolo")
                p14, p15 = st.columns(2)
                baud = p14.text_input("Baud rate")
                terminal = p15.text_input("Conector / terminal / interfaz física")
                port_verification = st.selectbox(
                    "Verificación del puerto",
                    ["UNVERIFIED", "USER_DECLARED", "VERIFIED_FROM_SOURCE", "VERIFIED_EXPERIMENTALLY"],
                )
                source_ref = st.text_input("Fuente OEM / informe de ensayo")
                srev, sloc = st.columns(2)
                source_revision = srev.text_input("Revisión de la fuente")
                source_location = sloc.text_input("Página / sección / tabla / ubicación")
                evidence_text = st.text_area("Fragmento de evidencia / resultado de ensayo", height=70)
                add_port = st.form_submit_button("Añadir puerto")
            if add_port:
                if not port_name.strip():
                    st.error("El nombre del puerto es obligatorio.")
                elif port_verification == "VERIFIED_FROM_SOURCE" and not (
                    source_ref.strip() and source_location.strip() and evidence_text.strip()
                ):
                    st.error("Para marcar un puerto como verificado por fuente OEM, indica fuente, ubicación y fragmento de evidencia.")
                elif port_verification == "VERIFIED_EXPERIMENTALLY" and not (
                    source_ref.strip() and evidence_text.strip()
                ):
                    st.error("Para marcar un puerto como verificado experimentalmente, indica el informe/ensayo y su evidencia.")
                else:
                    try:
                        port = {
                            "port_id": str(uuid.uuid4()),
                            "name": port_name.strip(),
                            "medium": medium.strip() or None,
                            "signal_type": signal.strip() or None,
                            "direction": direction,
                            "voltage_min_v": _parse_optional_float(voltage_min),
                            "voltage_max_v": _parse_optional_float(voltage_max),
                            "current_max_a": _parse_optional_float(current_max),
                            "power_max_w": _parse_optional_float(power_max),
                            "frequency_min_hz": _parse_optional_float(frequency_min),
                            "frequency_max_hz": _parse_optional_float(frequency_max),
                            "phase_count": int(phases) if phases.strip() else None,
                            "polarity": polarity.strip() or None,
                            "physical_layer": physical_layer.strip() or None,
                            "protocol": protocol.strip() or None,
                            "baud_rate": int(baud) if baud.strip() else None,
                            "terminal_specification": terminal.strip() or None,
                            "verification_status": port_verification,
                            "source_reference": source_ref.strip() or None,
                            "source_revision": source_revision.strip() or None,
                            "source_location": source_location.strip() or None,
                            "evidence_text": evidence_text.strip() or None,
                        }
                        from energy_engine.domain.models.port import Port
                        port = Port(**port).model_dump(exclude_none=True)
                        components[selected_id]["ports"].append(port)
                        st.success("Puerto añadido al componente.")
                    except (TypeError, ValueError) as exc:
                        st.error(f"Puerto inválido: {exc}")
            st.dataframe(components[selected_id]["ports"], width="stretch", hide_index=True)

    with tabs[3]:
        if not options:
            st.info("Registra primero un equipo comercial.")
        else:
            selected_id = st.selectbox(
                "Equipo / MPN",
                options,
                format_func=lambda value: labels[value],
                key="ese-connectivity-component",
            )
            selected_component = components[selected_id]
            profiles = selected_component.setdefault("connectivity_profiles", [])
            st.caption(
                "Registra únicamente interfaces y funciones que el fabricante declara para "
                "esta variante exacta. Una tarjeta opcional no equivale a conectividad integrada."
            )
            with st.form(f"ese-connectivity-profile-{selected_id}"):
                c1, c2, c3 = st.columns(3)
                interface_name = c1.text_input(
                    "Interfaz física / red *",
                    placeholder="RS-485, Ethernet, Wi-Fi, CAN, USB, LTE…",
                )
                implementation_status = c2.selectbox(
                    "Implementación en el equipo",
                    ["INTEGRATED", "OPTIONAL_MODULE", "GATEWAY_REQUIRED", "NOT_SUPPORTED", "UNKNOWN"],
                    format_func=lambda value: {
                        "INTEGRATED": "Integrada de fábrica",
                        "OPTIONAL_MODULE": "Tarjeta / accesorio opcional",
                        "GATEWAY_REQUIRED": "Requiere gateway comercial",
                        "NOT_SUPPORTED": "No soportada por el equipo",
                        "UNKNOWN": "Sin confirmar",
                    }[value],
                )
                protocol = c3.text_input(
                    "Protocolo / perfil",
                    placeholder="Modbus RTU, Modbus TCP, SunSpec, CANopen, MQTT, API OEM…",
                )
                c4, c5, c6 = st.columns(3)
                physical_layer = c4.text_input("Capa física", placeholder="RS-485, Ethernet 100BASE-TX…")
                communication_role = c5.selectbox(
                    "Rol de comunicación",
                    ["MASTER_CLIENT", "SLAVE_SERVER", "PEER", "PUBLISHER", "SUBSCRIBER", "UNKNOWN"],
                )
                connector = c6.text_input("Conector / terminal", placeholder="RJ45, bornera, M12, USB-C…")
                capabilities = st.multiselect(
                    "Funciones documentadas",
                    [
                        "telemetry_read", "remote_control", "configuration", "alarms",
                        "event_logs", "diagnostics", "firmware_update", "time_sync",
                        "local_web_interface", "cloud_monitoring",
                    ],
                    help="No marques una función por inferencia: debe figurar en documentación OEM o ensayo.",
                )
                telemetry_points_raw = st.text_input(
                    "Variables / registros disponibles",
                    placeholder="Vdc; Idc; Pdc; Vac; Iac; energía; SOC; alarmas…",
                )
                c7, c8, c9 = st.columns(3)
                network_addressing = c7.text_input("Direccionamiento", placeholder="Dirección Modbus, IP fija/DHCP…")
                baud_rate_raw = c8.text_input("Baud rate (si aplica)", placeholder="9600")
                cloud_dependency = c9.selectbox(
                    "Dependencia de nube",
                    ["LOCAL_ONLY", "LOCAL_AND_CLOUD", "CLOUD_REQUIRED", "UNKNOWN"],
                    format_func=lambda value: {
                        "LOCAL_ONLY": "Operación local",
                        "LOCAL_AND_CLOUD": "Local y nube",
                        "CLOUD_REQUIRED": "Nube obligatoria",
                        "UNKNOWN": "Sin confirmar",
                    }[value],
                )
                c10, c11, c12 = st.columns(3)
                data_bits_raw = c10.text_input("Bits de datos", placeholder="8")
                parity = c11.text_input("Paridad", placeholder="None / Even / Odd")
                stop_bits_raw = c12.text_input("Bits de parada", placeholder="1")
                c13, c14 = st.columns(2)
                maximum_nodes_raw = c13.text_input("Nodos máximos del bus", placeholder="Según fabricante")
                maximum_cable_length_raw = c14.text_input("Longitud máxima de bus (m)", placeholder="Según fabricante")
                register_map_reference = st.text_input(
                    "Mapa de registros / objeto de datos",
                    placeholder="URL, documento, versión o referencia exacta",
                )
                documentation_reference = st.text_input(
                    "Manual de comunicaciones / API OEM",
                    placeholder="URL o nombre de documento",
                )
                optional_module_part_number = st.text_input(
                    "MPN de módulo opcional (si aplica)",
                    placeholder="Código exacto de tarjeta / gateway",
                )
                authentication_security = st.text_input(
                    "Autenticación / seguridad declarada",
                    placeholder="TLS, usuario/clave, certificados, sin autenticación…",
                )
                verification_status = st.selectbox(
                    "Verificación",
                    ["UNVERIFIED", "USER_DECLARED", "VERIFIED_FROM_SOURCE", "VERIFIED_EXPERIMENTALLY"],
                )
                source_reference = st.text_input("Fuente OEM / informe de ensayo")
                c15, c16 = st.columns(2)
                source_revision = c15.text_input("Revisión del documento")
                source_location = c16.text_input("Página / sección / tabla")
                evidence_text = st.text_area("Evidencia textual / resultado del ensayo", height=75)
                save_profile = st.form_submit_button("Guardar conectividad del MPN", type="primary")

            if save_profile:
                try:
                    def _optional_int(raw: str) -> int | None:
                        return int(raw.strip()) if raw.strip() else None

                    def _optional_float(raw: str) -> float | None:
                        return float(raw.strip().replace(",", ".")) if raw.strip() else None

                    profile = ConnectivityProfile(
                        profile_id=str(uuid.uuid4()),
                        interface_name=interface_name,
                        implementation_status=implementation_status,
                        physical_layer=physical_layer.strip() or None,
                        protocol=protocol.strip() or None,
                        communication_role=communication_role,
                        capabilities=capabilities,
                        telemetry_points=[
                            item.strip()
                            for item in telemetry_points_raw.replace(",", ";").split(";")
                            if item.strip()
                        ],
                        connector=connector.strip() or None,
                        network_addressing=network_addressing.strip() or None,
                        baud_rate=_optional_int(baud_rate_raw),
                        data_bits=_optional_int(data_bits_raw),
                        parity=parity.strip() or None,
                        stop_bits=_optional_int(stop_bits_raw),
                        maximum_nodes=_optional_int(maximum_nodes_raw),
                        maximum_cable_length_m=_optional_float(maximum_cable_length_raw),
                        register_map_reference=register_map_reference.strip() or None,
                        documentation_reference=documentation_reference.strip() or None,
                        optional_module_part_number=optional_module_part_number.strip() or None,
                        cloud_dependency=cloud_dependency,
                        authentication_security=authentication_security.strip() or None,
                        verification_status=verification_status,
                        source_reference=source_reference.strip() or None,
                        source_revision=source_revision.strip() or None,
                        source_location=source_location.strip() or None,
                        evidence_text=evidence_text.strip() or None,
                    )
                    profiles.append(profile.model_dump(exclude_none=True))
                    st.success("Perfil de conectividad añadido al equipo comercial.")
                    st.rerun()
                except (TypeError, ValueError) as exc:
                    st.error(f"Perfil de conectividad inválido: {exc}")

            if profiles:
                st.markdown("**Interfaces registradas para este MPN**")
                st.dataframe(
                    [
                        {
                            "Interfaz": item.get("interface_name"),
                            "Integración": item.get("implementation_status"),
                            "Protocolo": item.get("protocol"),
                            "Rol": item.get("communication_role"),
                            "Funciones": ", ".join(item.get("capabilities", [])),
                            "Telemetría": ", ".join(item.get("telemetry_points", [])),
                            "Verificación": item.get("verification_status"),
                            "Fuente": item.get("source_reference"),
                            "Ubicación": item.get("source_location"),
                        }
                        for item in profiles
                    ],
                    width="stretch",
                    hide_index=True,
                )
                remove_profile_id = st.selectbox(
                    "Perfil que se retirará",
                    [item.get("profile_id") for item in profiles],
                    format_func=lambda value: next(
                        (
                            f"{item.get('interface_name')} · {item.get('protocol') or 'protocolo pendiente'}"
                            for item in profiles
                            if item.get("profile_id") == value
                        ),
                        value,
                    ),
                    key=f"ese-remove-connectivity-{selected_id}",
                )
                if st.button("Retirar perfil de conectividad", key=f"ese-remove-connectivity-button-{selected_id}"):
                    selected_component["connectivity_profiles"] = [
                        item for item in profiles if item.get("profile_id") != remove_profile_id
                    ]
                    st.rerun()
            else:
                st.info("Este MPN aún no tiene interfaces nativas documentadas. El estado correcto es HOLD, no 'IoT compatible'.")

    with tabs[4]:
        if not components:
            st.info("El catálogo de trabajo está vacío.")
        else:
            rows = []
            for item in components.values():
                rows.append({
                    "ID": item["component_id"],
                    "Categoría": item["category"],
                    "Fabricante": item.get("manufacturer") or "—",
                    "Modelo": item.get("model") or "—",
                    "Tecnología": item.get("technology") or "—",
                    "Atributos": len(item["attributes"]),
                    "Puertos": len(item["ports"]),
                    "Cantidad": item["quantity"],
                    "Estado": item["record_status"],
                })
            st.dataframe(rows, width="stretch", hide_index=True)
        if components:
            payload = json.dumps(list(components.values()), ensure_ascii=False, indent=2)
            st.download_button("Exportar catálogo de equipos JSON", payload, "ese-component-catalog.json", "application/json")
            selected_remove = st.selectbox("Retirar de este espacio de trabajo", list(components),
                                           format_func=lambda value: labels[value], key="ese-remove-component")
            if st.button("Retirar componente", key="ese-remove-component-button"):
                del components[selected_remove]
                st.session_state["ese_connections"] = [
                    edge for edge in st.session_state["ese_connections"]
                    if edge["source_component_id"] != selected_remove
                    and edge["target_component_id"] != selected_remove
                ]
                st.rerun()


def render_architecture_page() -> None:
    _initialise()
    st.header("Arquitectura y conexiones")
    st.caption("Construye la topología mediante instancias y puertos reales. Los enlaces no se aprueban por coincidencia de marca o nombre.")
    components = _components()
    if len(components) < 2:
        st.info("Registra al menos dos equipos para definir una conexión.")
        return

    ids = list(components)
    labels = {key: _component_label(value) for key, value in components.items()}
    c1, c2 = st.columns(2)
    source_id = c1.selectbox("Equipo origen", ids, format_func=lambda value: labels[value], key="ese-edge-source")
    target_id = c2.selectbox("Equipo destino", ids, format_func=lambda value: labels[value], key="ese-edge-target")

    source_ports = components[source_id]["ports"]
    target_ports = components[target_id]["ports"]
    if not source_ports or not target_ports:
        st.warning("Ambos equipos deben tener puertos registrados antes de conectarlos.")
        return

    p1, p2 = st.columns(2)
    source_port_id = p1.selectbox(
        "Puerto de origen",
        [p["port_id"] for p in source_ports],
        format_func=lambda value: next(p["name"] for p in source_ports if p["port_id"] == value),
        key=f"ese-edge-source-port-{source_id}",
    )
    target_port_id = p2.selectbox(
        "Puerto de destino",
        [p["port_id"] for p in target_ports],
        format_func=lambda value: next(p["name"] for p in target_ports if p["port_id"] == value),
        key=f"ese-edge-target-port-{target_id}",
    )

    with st.form("ese-add-connection"):
        c3, c4, c5 = st.columns(3)
        design_voltage = c3.text_input("Tensión de diseño (V)")
        design_current = c4.text_input("Corriente de diseño (A)")
        design_power = c5.text_input("Potencia de diseño (W)")
        design_label = st.text_input("Identificador / descripción del tramo")
        submitted = st.form_submit_button("Añadir conexión", type="primary")

    if submitted:
        st.session_state["ese_connections"].append({
            "connection_id": str(uuid.uuid4()),
            "source_component_id": source_id,
            "source_port_id": source_port_id,
            "target_component_id": target_id,
            "target_port_id": target_port_id,
            "design_point": {
                "voltage_v": _parse_optional_float(design_voltage),
                "current_a": _parse_optional_float(design_current),
                "power_w": _parse_optional_float(design_power),
            },
            "label": design_label.strip() or None,
        })
        st.success("Conexión registrada. Su compatibilidad todavía debe evaluarse.")

    rows = []
    for edge in st.session_state["ese_connections"]:
        src = components.get(edge["source_component_id"])
        dst = components.get(edge["target_component_id"])
        if not src or not dst:
            continue
        src_port = next((p for p in src["ports"] if p["port_id"] == edge["source_port_id"]), {})
        dst_port = next((p for p in dst["ports"] if p["port_id"] == edge["target_port_id"]), {})
        rows.append({
            "Conexión": edge.get("label") or edge["connection_id"],
            "Origen": f"{labels[src['component_id']]} · {src_port.get('name')}",
            "Destino": f"{labels[dst['component_id']]} · {dst_port.get('name')}",
            "V diseño": edge["design_point"].get("voltage_v"),
            "I diseño": edge["design_point"].get("current_a"),
            "P diseño": edge["design_point"].get("power_w"),
        })
    if rows:
        st.dataframe(rows, width="stretch", hide_index=True)
        connection_ids = [edge["connection_id"] for edge in st.session_state["ese_connections"]]
        remove_id = st.selectbox("Conexión que se retirará", connection_ids, key="ese-remove-edge")
        if st.button("Retirar conexión"):
            st.session_state["ese_connections"] = [
                edge for edge in st.session_state["ese_connections"]
                if edge["connection_id"] != remove_id
            ]
            st.rerun()


def render_compatibility_page() -> None:
    _initialise()
    st.header("Compatibilidad eléctrica del sistema solar")
    st.caption("PASS requiere evidencia suficiente para las reglas disponibles. FAIL indica una infracción demostrada. HOLD indica información incompleta o reglas físicas aún no implementadas.")
    components = _components()
    if not st.session_state["ese_connections"]:
        st.info("Define conexiones en Arquitectura y conexiones.")
        return
    reports = []
    for edge in st.session_state["ese_connections"]:
        source = components.get(edge["source_component_id"])
        target = components.get(edge["target_component_id"])
        if not source or not target:
            continue
        source_port = next((p for p in source["ports"] if p["port_id"] == edge["source_port_id"]), None)
        target_port = next((p for p in target["ports"] if p["port_id"] == edge["target_port_id"]), None)
        if source_port is None or target_port is None:
            continue
        report = evaluate_connection(source, source_port, target, target_port, edge.get("design_point"))
        reports.append((edge, report))
    status_counts = {status: sum(report.status == status for _, report in reports) for status in ("PASS", "FAIL", "HOLD")}
    c1, c2, c3 = st.columns(3)
    c1.metric("PASS", status_counts["PASS"])
    c2.metric("FAIL", status_counts["FAIL"])
    c3.metric("HOLD", status_counts["HOLD"])
    table = []
    for edge, report in reports:
        table.append({"Conexión": edge.get("label") or edge["connection_id"],
                      "Origen": report.source_component + " / " + report.source_port,
                      "Destino": report.target_component + " / " + report.target_port,
                      "Estado": report.status,
                      "Reglas": len(report.checks)})
        with st.expander(f"{report.status} · {edge.get('label') or edge['connection_id']}"):
            for check in report.checks:
                st.write({"Regla": check.rule_id, "Evaluación": check.title,
                          "Estado": check.status, "Diagnóstico": check.message,
                          "Evidencia": check.evidence})
    st.dataframe(table, width="stretch", hide_index=True)
    st.download_button("Exportar matriz de compatibilidad CSV",
                       pd.DataFrame(table).to_csv(index=False).encode("utf-8-sig"),
                       "ese-compatibility-matrix.csv", "text/csv")


def render_requirements_page() -> None:
    _initialise()
    st.header("Requisitos y evaluación de alternativas")
    st.caption("Define límites de proyecto independientes de marcas. La evaluación utiliza atributos registrados y su estado de verificación.")
    components = _components()
    with st.form("ese-requirement-form"):
        c1, c2, c3, c4 = st.columns(4)
        attribute = c1.text_input("Atributo requerido", placeholder="Ej. rated_power")
        operator = c2.selectbox("Operador", [">=", "<=", ">", "<", "=="])
        value = c3.text_input("Valor")
        unit = c4.text_input("Unidad")
        requirement_name = st.text_input("Descripción del requisito")
        submitted = st.form_submit_button("Añadir requisito")
    if submitted:
        if not attribute.strip() or not value.strip():
            st.error("Atributo y valor son obligatorios.")
        else:
            try:
                parsed = _parse_value(value)
                st.session_state["ese_requirements"].append({
                    "requirement_id": str(uuid.uuid4()),
                    "name": requirement_name.strip() or attribute.strip(),
                    "attribute": attribute.strip(),
                    "operator": operator,
                    "value": parsed,
                    "unit": unit.strip() or None,
                })
                st.success("Requisito añadido.")
            except ValueError as exc:
                st.error(str(exc))
    requirements = st.session_state["ese_requirements"]
    if requirements:
        st.subheader("Requisitos configurados")
        st.dataframe(requirements, width="stretch", hide_index=True)
        results = []
        for component in components.values():
            for requirement in requirements:
                result = evaluate_requirement(component, requirement)
                result["requirement_name"] = requirement["name"]
                results.append(result)
        if results:
            st.subheader("Evaluación por equipo")
            st.dataframe(results, width="stretch", hide_index=True)
            frame = pd.DataFrame(results)
            st.download_button("Exportar evaluación CSV", frame.to_csv(index=False).encode("utf-8-sig"),
                               "ese-requirement-evaluation.csv", "text/csv")
        req_id = st.selectbox("Requisito que se retirará", [r["requirement_id"] for r in requirements])
        if st.button("Retirar requisito"):
            st.session_state["ese_requirements"] = [r for r in requirements if r["requirement_id"] != req_id]
            st.rerun()


def render_audit_page() -> None:
    _initialise()
    st.header("Auditoría, BOM y exportación")
    components = _components()
    project = st.session_state["ese_project"]
    connections = st.session_state["ese_connections"]
    requirements = st.session_state["ese_requirements"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Equipos", len(components))
    c2.metric("Conexiones", len(connections))
    c3.metric("Requisitos", len(requirements))
    c4.metric("Documentos", len(st.session_state["ese_documents"]))
    bom = []
    for item in components.values():
        bom.append({
            "component_id": item["component_id"],
            "category": item["category"],
            "manufacturer": item.get("manufacturer"),
            "model": item.get("model"),
            "technology": item.get("technology"),
            "quantity": item.get("quantity", 1),
            "unit_cost": item.get("cost"),
            "attributes_count": len(item.get("attributes", [])),
            "ports_count": len(item.get("ports", [])),
            "record_status": item.get("record_status"),
        })
    st.subheader("Lista de materiales")
    if bom:
        st.dataframe(bom, width="stretch", hide_index=True)
    else:
        st.info("La BOM está vacía.")
    snapshot = {
        "schema_version": "1.0",
        "project": project,
        "components": list(components.values()),
        "connections": connections,
        "requirements": requirements,
        "documents": list(st.session_state["ese_documents"].values()),
        "exported_at": datetime.now(timezone.utc).isoformat(),
    }
    json_payload = json.dumps(snapshot, ensure_ascii=False, indent=2)
    st.download_button("Exportar espacio de trabajo completo JSON", json_payload,
                       "energy-systems-engine-workspace.json", "application/json", type="primary")
    if bom:
        st.download_button("Exportar BOM CSV", pd.DataFrame(bom).to_csv(index=False).encode("utf-8-sig"),
                           "energy-systems-engine-bom.csv", "text/csv")
    imported = st.file_uploader("Importar espacio de trabajo JSON", type=["json"], key="ese-workspace-import")
    if imported is not None and st.button("Cargar espacio de trabajo importado"):
        try:
            data = json.loads(imported.getvalue().decode("utf-8"))
            st.session_state["ese_project"] = data.get("project", project)
            st.session_state["ese_components"] = {item["component_id"]: item for item in data.get("components", [])}
            st.session_state["ese_connections"] = data.get("connections", [])
            st.session_state["ese_requirements"] = data.get("requirements", [])
            st.session_state["ese_documents"] = {item["document_id"]: item for item in data.get("documents", [])}
            st.success("Espacio de trabajo importado.")
            st.rerun()
        except (ValueError, KeyError, TypeError) as exc:
            st.error(f"No se pudo importar el espacio de trabajo: {exc}")
    st.warning("Los datos creados en una sesión de Streamlit no son una base de datos multiusuario persistente. Exporta el espacio de trabajo para conservarlo; la persistencia compartida requiere configurar almacenamiento externo.")
