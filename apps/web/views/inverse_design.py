from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from energy_engine.physics.pv.variable_catalog import get_solar_variables
from energy_engine.selection.inverse_design import (
    build_component_requirements,
    get_equation_inventory,
    get_inverse_targets,
    get_model_inventory,
    merge_design_inputs,
    run_inverse_design,
)
from energy_engine.sourcing.supplier_search import (
    SupplierCredentials,
    build_parametric_search_query,
    provider_status,
    search_mouser,
    search_nexar,
)

_REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
_BASELINE_PATH = _REPOSITORY_ROOT / "data" / "reference_cases" / "ng-demo-165" / "device_selection_baseline.json"

_COMPONENT_TYPE_BY_ASSET = {
    "pv_module": "pv_module",
    "solar_charge_controller_mppt": "mppt_controller",
    "battery": "battery",
    "inverter_dc_ac": "inverter",
    "ac_energy_meter": "ac_meter",
    "embedded_data_acquisition_devkit": None,
}
_ATTRIBUTE_MAP = {
    "maximum_power_w": ("maximum_power_w", "W"),
    "nominal_voltage_v": ("battery_voltage_nominal_v", "V"),
    "nominal_capacity_ah": ("capacity_ah", "Ah"),
    "continuous_ac_power_w": ("inverter_continuous_power_w", "W"),
    "surge_ac_power_w": ("inverter_surge_power_w", "W"),
}
_ROLE_SLOTS = (
    ("Módulo fotovoltaico", "pv_module", "PV module"),
    ("Controlador MPPT", "mppt_controller", "MPPT controller"),
    ("Batería / BESS", "battery", "Battery"),
    ("Inversor DC/AC", "inverter", "Inverter"),
    ("Medidor AC", "ac_meter", "AC meter"),
    ("Interfaz RS-485 aislada", "rs485_transceiver", "RS-485 interface"),
    ("Convertidor DC/DC auxiliar", "dc_dc_converter", "Auxiliary DC/DC"),
    ("Cable", "cable", "Cable"),
    ("Fusible DC", "dc_fuse", "DC fuse"),
    ("Conector eléctrico", "connector", "Electrical connector"),
    ("Seccionador FV DC", "disconnect_switch", "PV DC disconnect"),
    ("Protección automática AC", "circuit_breaker", "AC circuit breaker"),
    ("Protección contra sobretensiones", "spd", "Surge protective device"),
    ("Protección diferencial AC", "rcd", "Residual current device"),
    ("Barra de distribución DC", "busbar", "DC busbar"),
)
_VERIFICATION_OPTIONS = [
    "USER_DECLARED",
    "UNVERIFIED_CANDIDATE",
    "VERIFIED_FROM_SOURCE",
    "VERIFIED_EXPERIMENTALLY",
    "MEASURED",
    "VERIFIED_NORMATIVE_SOURCE",
]


SUPPLIER_FAMILY_COMPONENT_TYPES = {
    "Interfaz RS-485 aislada": "rs485_transceiver",
    "Convertidor DC/DC 12.8 V a 5 V": "dc_dc_converter",
    "Fusible DC de batería": "dc_fuse",
    "Seccionador FV DC": "disconnect_switch",
    "Interruptor automático AC": "circuit_breaker",
    "Protector contra sobretensiones DC": "spd",
    "Interruptor diferencial AC": "rcd",
    "Barra colectora DC": "busbar",
    "Cable fotovoltaico DC": "cable",
    "Conector fotovoltaico": "connector",
    "Batería LiFePO4": "battery",
    "Controlador MPPT": "mppt_controller",
    "Inversor DC/AC": "inverter",
    "Módulo fotovoltaico": "pv_module",
    "Otro componente": None,
}
FAMILY_REQUIREMENT_VARIABLES = {
    "Interfaz RS-485 aislada": set(),
    "Convertidor DC/DC 12.8 V a 5 V": {"inverter_dc_current_continuous_a"},
    "Fusible DC de batería": {"inverter_dc_current_continuous_a", "inverter_dc_current_surge_a"},
    "Seccionador FV DC": {"string_voc_cold_v", "pv_design_current_a"},
    "Interruptor automático AC": {"ac_active_power_w"},
    "Protector contra sobretensiones DC": {"string_voc_cold_v"},
    "Interruptor diferencial AC": set(),
    "Barra colectora DC": {"inverter_dc_current_continuous_a", "inverter_dc_current_surge_a"},
    "Cable fotovoltaico DC": {"pv_design_current_a", "dc_voltage_drop_v", "corrected_ampacity_a"},
    "Conector fotovoltaico": {"pv_design_current_a"},
    "Batería LiFePO4": {"battery_bank_nominal_energy_kwh", "inverter_dc_current_continuous_a", "inverter_dc_current_surge_a", "mppt_battery_charge_current_a"},
    "Controlador MPPT": {"pv_dc_power_estimate_w", "mppt_battery_charge_current_a", "string_voc_cold_v", "string_vmp_hot_v"},
    "Inversor DC/AC": {"inverter_dc_current_continuous_a", "inverter_dc_current_surge_a"},
    "Módulo fotovoltaico": {"pv_dc_power_estimate_w", "string_voc_cold_v", "array_isc_a"},
    "Otro componente": set(),
}


def _component_label(component: dict[str, Any]) -> str:
    manufacturer = component.get("manufacturer") or "Fabricante no indicado"
    model = component.get("model") or "Modelo no indicado"
    category = component.get("category") or component.get("component_type_id") or "Componente"
    return f"{manufacturer} · {model} [{category}]"


def _seed_reference_case() -> tuple[int, int]:
    if not _BASELINE_PATH.is_file():
        raise FileNotFoundError(f"No se encontró la línea base: {_BASELINE_PATH}")
    with _BASELINE_PATH.open("r", encoding="utf-8") as stream:
        baseline = json.load(stream)

    components = st.session_state.setdefault("ese_components", {})
    added = 0
    existing = 0
    for asset in baseline.get("selected_assets", []):
        asset_id = str(asset.get("asset_id") or asset.get("model"))
        component_id = f"NG165:{asset_id}"
        if component_id in components:
            existing += 1
            continue

        component_type = _COMPONENT_TYPE_BY_ASSET.get(asset.get("category"))
        attributes = []
        for raw_name, raw_value in (asset.get("declared_project_rating") or {}).items():
            mapped = _ATTRIBUTE_MAP.get(raw_name)
            if mapped is None:
                continue
            variable_id, unit = mapped
            attributes.append({
                "name": variable_id,
                "value": raw_value,
                "unit": unit,
                "verification_status": "UNVERIFIED_CANDIDATE",
                "provenance": {
                    "source": "data/reference_cases/ng-demo-165/device_selection_baseline.json",
                    "source_location": f"selected_assets[{asset_id}].declared_project_rating.{raw_name}",
                    "note": asset.get("notes", ""),
                },
            })

        components[component_id] = {
            "component_id": component_id,
            "asset_id": asset_id,
            "category": asset.get("category", "Componente externo"),
            "component_type_id": component_type,
            "manufacturer": asset.get("manufacturer"),
            "model": asset.get("model"),
            "technology": (asset.get("declared_project_rating") or {}).get("chemistry"),
            "quantity": 1,
            "description": asset.get("notes", ""),
            "attributes": attributes,
            "ports": [],
            "document_ids": [],
            "record_status": "REGISTERED_UNVERIFIED",
            "selection_status": asset.get("selection_status", "SELECTED"),
        }
        added += 1

    st.session_state["inverse_held_assets"] = baseline.get("held_assets", [])
    st.session_state["inverse_external_queue"] = baseline.get("external_device_selection_queue", [])
    project = st.session_state.setdefault("ese_project", {})
    project.update({
        "name": "NG-DEMO-165",
        "country": project.get("country") or "Perú",
        "topology": project.get("topology") or "off_grid",
    })
    return added, existing


def _component_attribute_values(component: dict[str, Any]) -> dict[str, dict[str, Any]]:
    raw_attributes = component.get("attributes", [])
    if isinstance(raw_attributes, dict):
        iterable = [
            {"name": name, **(value if isinstance(value, dict) else {"value": value})}
            for name, value in raw_attributes.items()
        ]
    else:
        iterable = raw_attributes

    values: dict[str, dict[str, Any]] = {}
    for attribute in iterable:
        name = attribute.get("attribute_id") or attribute.get("name") or attribute.get("id")
        if not name or attribute.get("value") is None:
            continue
        values[str(name)] = {
            "value": attribute.get("value"),
            "unit": attribute.get("unit") or attribute.get("unit_si"),
            "verification_status": attribute.get("verification_status", "UNKNOWN"),
            "provenance": attribute.get("provenance", {}),
            "component_id": component.get("component_id"),
            "component": _component_label(component),
        }
    return values


def _selected_component_values(
    components: dict[str, dict[str, Any]],
    selected_ids: dict[str, str | None],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    values: dict[str, dict[str, Any]] = {}
    conflicts: list[dict[str, Any]] = []
    for slot_label, component_id in selected_ids.items():
        if not component_id or component_id not in components:
            continue
        component = components[component_id]
        for variable_id, record in _component_attribute_values(component).items():
            if variable_id in values:
                current = values[variable_id]
                if str(current.get("value")) != str(record.get("value")):
                    conflicts.append({
                        "variable_id": variable_id,
                        "first_component": current.get("component"),
                        "first_value": current.get("value"),
                        "second_component": record.get("component"),
                        "second_value": record.get("value"),
                    })
                    values[variable_id] = {
                        "value": None,
                        "verification_status": "CONFLICT",
                        "unit": current.get("unit") or record.get("unit"),
                        "provenance": {"conflict": conflicts[-1]},
                    }
                continue
            values[variable_id] = record
    return values, conflicts


def _manual_values() -> dict[str, dict[str, Any]]:
    return dict(st.session_state.get("inverse_manual_values", {}))


def _add_manual_value() -> None:
    variables = get_solar_variables()
    by_label = {f"{item.get('label', item['id'])} · {item['id']}": item for item in variables}
    with st.form("inverse-design-add-parameter", clear_on_submit=True):
        st.markdown("**Agregar un dato técnico o un objetivo de diseño**")
        variable_label = st.selectbox("Variable", list(by_label), key="inverse_add_variable")
        definition = by_label[variable_label]
        c1, c2 = st.columns([2, 1])
        raw_value = c1.text_input("Valor numérico", placeholder="No se aplican valores predeterminados")
        c2.text_input("Unidad del catálogo", value=definition.get("unit") or "—", disabled=True)
        role = st.selectbox(
            "Tipo de dato",
            ["Dato conocido", "Objetivo de diseño / salida requerida"],
        )
        verification = st.selectbox(
            "Estado de verificación",
            _VERIFICATION_OPTIONS,
            index=0,
            help="Un objetivo de diseño no es un dato OEM. Un valor inferido tampoco se convierte en dato verificado.",
        )
        source = st.text_input("Documento, URL o referencia de medición")
        source_location = st.text_input("Página, tabla, sección o ubicación")
        evidence = st.text_area("Fragmento de evidencia / condición de referencia", height=70)
        with st.expander("Metadatos normativos (obligatorios para variables de clase F)"):
            c1, c2 = st.columns(2)
            jurisdiction = c1.text_input("Jurisdicción")
            standard = c2.text_input("Norma / código")
            c3, c4 = st.columns(2)
            edition = c3.text_input("Edición")
            clause = c4.text_input("Cláusula / tabla")
            c5, c6 = st.columns(2)
            document = c5.text_input("Documento normativo")
            page = c6.text_input("Página")
        submitted = st.form_submit_button("Agregar al conjunto de datos")

    if submitted:
        token = raw_value.strip().replace(",", ".")
        try:
            value = float(token)
        except ValueError:
            st.error("Ingresa un valor numérico válido.")
            return
        if not math_is_finite(value):
            st.error("El valor debe ser finito.")
            return

        status = "USER_DECLARED_TARGET" if role.startswith("Objetivo") else verification
        provenance = {
            "source": source.strip() or None,
            "source_location": source_location.strip() or None,
            "evidence_text": evidence.strip() or None,
        }
        if status in {"VERIFIED_FROM_SOURCE", "VERIFIED_EXPERIMENTALLY", "MEASURED"}:
            missing_evidence = [
                label for label, value in (
                    ("documento / instrumento", source.strip()),
                    ("página / ubicación / timestamp", source_location.strip()),
                    ("fragmento / lectura / condición", evidence.strip()),
                )
                if not value
            ]
            if missing_evidence:
                st.error(
                    "No se puede marcar como verificado sin evidencia: "
                    + ", ".join(missing_evidence)
                    + "."
                )
                return

        if status == "VERIFIED_NORMATIVE_SOURCE":
            provenance.update({
                "jurisdiction": jurisdiction.strip() or None,
                "standard": standard.strip() or None,
                "edition": edition.strip() or None,
                "clause_or_table": clause.strip() or None,
                "document": document.strip() or None,
                "page": page.strip() or None,
            })
            missing = [key for key in (
                "jurisdiction", "standard", "edition", "clause_or_table", "document", "page"
            ) if not provenance.get(key)]
            if missing:
                st.error("La evidencia normativa está incompleta: " + ", ".join(missing))
                return

        variable_id = definition["id"]
        current = st.session_state.setdefault("inverse_manual_values", {})
        current[variable_id] = {
            "value": value,
            "unit": definition.get("unit"),
            "verification_status": status,
            "source_role": definition.get("source_role"),
            "provenance": provenance,
            "record_type": "design_target" if role.startswith("Objetivo") else "known_input",
        }
        st.session_state["inverse_manual_values"] = current
        st.success(f"Se agregó {variable_id} = {value} {definition.get('unit') or ''}.")


def math_is_finite(value: float) -> bool:
    return value == value and value not in (float("inf"), float("-inf"))


def _variable_labels() -> dict[str, str]:
    return {
        item["id"]: f"{item.get('label', item['id'])} [{item.get('unit') or '—'}]"
        for item in get_solar_variables()
    }


def _render_equation_choices(known: dict[str, Any]) -> dict[str, str]:
    choices: dict[str, str] = {}
    labels = _variable_labels()
    for formula in get_equation_inventory():
        equation_id = formula["id"]
        output_id = formula["output"]
        if output_id not in known:
            continue
        missing = [
            item for item in formula.get("inputs", [])
            if item not in known or known[item].get("value") is None
        ]
        available = [item for item in get_inverse_targets(equation_id) if item in missing]
        if not available:
            continue
        with st.expander(f"{equation_id} · {formula['title']}"):
            st.caption(f"Objetivo disponible: {output_id} = {known[output_id].get('value')} {known[output_id].get('unit') or ''}")
            st.write("Incógnitas: " + ", ".join(missing))
            options = ["Automático si queda una sola incógnita"] + available
            selected = st.selectbox(
                "Variable que se despejará",
                options,
                key=f"inverse-choice-{equation_id}",
            )
            if selected != options[0]:
                choices[equation_id] = selected
    return choices




def _supplier_credentials() -> SupplierCredentials:
    secret_values: dict[str, str] = {}
    try:
        secret_values = {
            "mouser_api_key": str(st.secrets.get("MOUSER_API_KEY", "") or ""),
            "nexar_client_id": str(st.secrets.get("NEXAR_CLIENT_ID", "") or ""),
            "nexar_client_secret": str(st.secrets.get("NEXAR_CLIENT_SECRET", "") or ""),
        }
    except Exception:
        secret_values = {}
    return SupplierCredentials(
        mouser_api_key=secret_values.get("mouser_api_key") or os.getenv("MOUSER_API_KEY"),
        nexar_client_id=secret_values.get("nexar_client_id") or os.getenv("NEXAR_CLIENT_ID"),
        nexar_client_secret=secret_values.get("nexar_client_secret") or os.getenv("NEXAR_CLIENT_SECRET"),
    )


def _render_supplier_search(result: dict[str, Any] | None) -> None:
    st.subheader("5. Búsqueda comercial universal")
    st.caption(
        "Busca componentes por familia, MPN y requisitos derivados. Los conectores Mouser y Nexar/Octopart "
        "devuelven candidatos de catálogo; ninguna coincidencia de palabras equivale a conformidad técnica."
    )
    credentials = _supplier_credentials()
    statuses = provider_status(credentials)
    st.dataframe(
        pd.DataFrame([
            {
                "Fuente": item["provider"],
                "Conexión": "Configurada" if item["configured"] else "Credenciales pendientes",
                "Cobertura": item["scope"],
            }
            for item in statuses
        ]),
        use_container_width=True,
        hide_index=True,
    )

    requirement_values: dict[str, Any] = {}
    if result:
        allowed_variables = FAMILY_REQUIREMENT_VARIABLES.get(family_label, set())
        variable_units = {item["id"]: item.get("unit") for item in get_solar_variables()}
        for variable_id in allowed_variables:
            record = result.get("values", {}).get(variable_id)
            if isinstance(record, dict) and record.get("value") is not None:
                requirement_values[variable_id] = {
                    "value": record.get("value"),
                    "unit": record.get("unit") or variable_units.get(variable_id),
                }

    family_options = [
        "Interfaz RS-485 aislada",
        "Convertidor DC/DC 12.8 V a 5 V",
        "Fusible DC de batería",
        "Seccionador FV DC",
        "Interruptor automático AC",
        "Protector contra sobretensiones DC",
        "Interruptor diferencial AC",
        "Barra colectora DC",
        "Cable fotovoltaico DC",
        "Conector fotovoltaico",
        "Batería LiFePO4",
        "Controlador MPPT",
        "Inversor DC/AC",
        "Módulo fotovoltaico",
        "Otro componente",
    ]
    family_label = st.selectbox(
        "Familia / función del componente que falta",
        family_options,
        key="inverse_supplier_family",
    )
    c1, c2 = st.columns([3, 1])
    custom_query = c1.text_input(
        "Búsqueda adicional / MPN / descripción",
        placeholder="Ej. aislamiento 2.5 kVrms, 3.3 V logic, 9600 bps",
        key="inverse_supplier_query",
    )
    limit = c2.number_input(
        "Resultados por proveedor",
        min_value=1,
        max_value=50,
        value=20,
        step=1,
        key="inverse_supplier_limit",
    )
    generated_query = build_parametric_search_query(
        family_label, requirement_values, custom_query
    )
    st.caption(f"Consulta generada: {generated_query}")

    configured_sources = [
        item["provider"] for item in statuses
        if item["configured"] and item["provider"] in {"Mouser", "Nexar / Octopart"}
    ]
    source_options = ["Mouser", "Nexar / Octopart"]
    selected_sources = st.multiselect(
        "Catálogos a consultar",
        source_options,
        default=configured_sources,
        key="inverse_supplier_sources",
    )

    if st.button("Buscar alternativas comerciales", type="primary", key="inverse_supplier_search"):
        found: list[dict[str, Any]] = []
        errors: list[str] = []
        if not selected_sources:
            st.warning("Selecciona al menos una fuente configurada.")
        else:
            for source in selected_sources:
                try:
                    if source == "Mouser":
                        if not credentials.mouser_api_key:
                            errors.append("Mouser: falta MOUSER_API_KEY.")
                            continue
                        found.extend(search_mouser(
                            generated_query,
                            api_key=credentials.mouser_api_key,
                            limit=int(limit),
                        ))
                    elif source == "Nexar / Octopart":
                        if not credentials.nexar_client_id or not credentials.nexar_client_secret:
                            errors.append("Nexar: faltan NEXAR_CLIENT_ID / NEXAR_CLIENT_SECRET.")
                            continue
                        found.extend(search_nexar(
                            generated_query,
                            client_id=credentials.nexar_client_id,
                            client_secret=credentials.nexar_client_secret,
                            country="PE",
                            currency="USD",
                            limit=int(limit),
                        ))
                except Exception as exc:
                    errors.append(f"{source}: {type(exc).__name__}: {exc}")

            st.session_state["inverse_supplier_results"] = found
            st.session_state["inverse_supplier_errors"] = errors
            st.session_state["inverse_supplier_query_used"] = generated_query
            st.session_state["inverse_supplier_family_used"] = family_label
            st.rerun()

    for message in st.session_state.get("inverse_supplier_errors", []):
        st.warning(message)

    candidates = st.session_state.get("inverse_supplier_results", [])
    if candidates:
        rows = []
        for index, item in enumerate(candidates):
            prices = item.get("price_breaks") or []
            price_text = "; ".join(
                f"{price.get('quantity') or '—'}+: {price.get('price')} {price.get('currency') or ''}"
                for price in prices[:3]
            )
            rows.append({
                "ID": index,
                "Fuente": item.get("provider"),
                "Fabricante": item.get("manufacturer"),
                "MPN": item.get("mpn"),
                "N.º distribuidor": item.get("distributor_part_number"),
                "Descripción": item.get("description"),
                "Distribuidor": item.get("seller"),
                "Stock": item.get("stock_quantity") or item.get("availability"),
                "Precio por tramo": price_text,
                "Plazo (días)": item.get("lead_time_days") or item.get("lead_time"),
                "Estado ciclo de vida": item.get("lifecycle"),
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        selected_index = st.selectbox(
            "Candidato para incorporar al proyecto",
            list(range(len(candidates))),
            format_func=lambda value: (
                f"{candidates[value].get('manufacturer') or 'Fabricante desconocido'} · "
                f"{candidates[value].get('mpn') or 'MPN desconocido'} · "
                f"{candidates[value].get('provider')}"
            ),
            key="inverse_supplier_candidate",
        )
        selected_candidate = candidates[selected_index]
        if selected_candidate.get("datasheet_url"):
            st.link_button("Abrir datasheet", selected_candidate["datasheet_url"])
        if selected_candidate.get("product_url"):
            st.link_button("Abrir oferta / producto", selected_candidate["product_url"])

        if st.button("Incorporar como candidato no verificado", key="inverse_supplier_add_candidate"):
            component_id = "SUP:" + hashlib.sha256(
                (
                    str(selected_candidate.get("provider"))
                    + "|"
                    + str(selected_candidate.get("manufacturer"))
                    + "|"
                    + str(selected_candidate.get("mpn"))
                ).encode("utf-8")
            ).hexdigest()[:16]
            components = st.session_state.setdefault("ese_components", {})
            if component_id not in components:
                components[component_id] = {
                    "component_id": component_id,
                    "category": st.session_state.get("inverse_supplier_family_used", family_label),
                    "component_type_id": SUPPLIER_FAMILY_COMPONENT_TYPES.get(st.session_state.get("inverse_supplier_family_used", family_label)),
                    "manufacturer": selected_candidate.get("manufacturer"),
                    "model": selected_candidate.get("mpn"),
                    "quantity": 1,
                    "description": selected_candidate.get("description"),
                    "attributes": [],
                    "source_catalog_attributes": selected_candidate.get("attributes") or {},
                    "supplier_offer": {
                        "provider": selected_candidate.get("provider"),
                        "distributor_part_number": selected_candidate.get("distributor_part_number"),
                        "seller": selected_candidate.get("seller"),
                        "availability": selected_candidate.get("availability"),
                        "stock_quantity": selected_candidate.get("stock_quantity"),
                        "price_breaks": selected_candidate.get("price_breaks") or [],
                        "lead_time": selected_candidate.get("lead_time_days") or selected_candidate.get("lead_time"),
                        "product_url": selected_candidate.get("product_url"),
                    },
                    "document_ids": [],
                    "ports": [],
                    "record_status": "SUPPLIER_CANDIDATE_UNVERIFIED",
                    "selection_status": "CANDIDATE",
                    "provenance": {
                        "provider": selected_candidate.get("provider"),
                        "query": st.session_state.get("inverse_supplier_query_used"),
                        "datasheet_url": selected_candidate.get("datasheet_url"),
                        "product_url": selected_candidate.get("product_url"),
                        "retrieved_from_supplier_api": True,
                    },
                }
                st.success(f"Candidato incorporado: {component_id}. Revisa su datasheet antes de utilizar atributos.")
                st.rerun()
            else:
                st.info("Este candidato ya está registrado en el proyecto.")
    else:
        st.info("Todavía no hay resultados de búsqueda en esta sesión.")

    st.warning(
        "Mouser y Nexar/Octopart se orientan principalmente a componentes electrónicos y automatización. "
        "Para paneles FV, controladores MPPT, inversores y baterías comerciales puede ser necesario consultar "
        "catálogos OEM o distribuidores especializados. Esos productos se incorporan mediante documentación OEM "
        "y ofertas trazables; no se presentarán como resultados de Mouser si no aparecen en su API."
    )

def render_inverse_design_page() -> None:
    st.header("Diseño inverso del sistema fotovoltaico")
    st.caption(
        "Selecciona equipos ancla, fija objetivos y condiciones, y despeja los parámetros restantes "
        "mediante las ecuaciones registradas. Los resultados conservan su procedencia y estado."
    )
    st.info(
        "La ingeniería inversa no inventa datos OEM ni normativos. "
        "Los resultados calculados con candidatos o supuestos se marcan CANDIDATE; "
        "los datos críticos ausentes permanecen HOLD."
    )

    components: dict[str, dict[str, Any]] = st.session_state.setdefault("ese_components", {})
    with st.expander("Preparar el caso NG-DEMO-165", expanded=not bool(components)):
        st.write(
            "Importa la selección inicial ya registrada en la línea base del proyecto: "
            "CSUN165-36M, XTRA2210N-XDS2, LP12100GB001, IP500-12-Plus, SDM120-M MID y ESP32-S3 DevKit."
        )
        if st.button("Cargar componentes seleccionados de NG-DEMO-165", type="primary"):
            try:
                added, existing = _seed_reference_case()
                st.success(f"Activos incorporados: {added}. Ya existían: {existing}.")
                st.rerun()
            except (OSError, ValueError, KeyError) as exc:
                st.error(f"No se pudo importar la línea base: {exc}")

    components = st.session_state.get("ese_components", {})
    selected_ids: dict[str, str | None] = {}
    st.subheader("1. Selección de componentes ancla")
    if not components:
        st.warning("Primero importa NG-DEMO-165 o registra equipos en el catálogo de componentes.")
    else:
        columns = st.columns(2)
        for index, (label, component_type, _) in enumerate(_ROLE_SLOTS):
            compatible = [
                key for key, item in components.items()
                if item.get("component_type_id") == component_type
            ]
            # Include custom components only when their declared category clearly matches the slot.
            if not compatible:
                compatible = [
                    key for key, item in components.items()
                    if str(item.get("category", "")).casefold() == component_type.casefold()
                ]
            with columns[index % 2]:
                options: list[str | None] = [None] + compatible
                selected = st.selectbox(
                    label,
                    options,
                    format_func=lambda value: "— No seleccionado —" if value is None else _component_label(components[value]),
                    key=f"inverse-anchor-{component_type}",
                )
                selected_ids[component_type] = selected

    selected_components = {
        component_type: component_id
        for component_type, component_id in selected_ids.items()
        if component_id
    }
    if selected_components:
        selected_rows = [
            {
                "Rol": next(label for label, type_id, _ in _ROLE_SLOTS if type_id == component_type),
                "Fabricante": components[component_id].get("manufacturer"),
                "Modelo": components[component_id].get("model"),
                "Estado": components[component_id].get("record_status"),
            }
            for component_type, component_id in selected_components.items()
        ]
        st.dataframe(pd.DataFrame(selected_rows), use_container_width=True, hide_index=True)

    component_values, component_conflicts = _selected_component_values(components, selected_components)
    manual_values = _manual_values()
    known_values, manual_conflicts = merge_design_inputs(component_values, manual_values)
    conflicts = component_conflicts + manual_conflicts

    if conflicts:
        st.error(
            "Hay valores contradictorios entre componentes seleccionados y/o datos manuales. "
            "Las variables en conflicto quedan bloqueadas en HOLD; no se elige un valor automáticamente."
        )
        st.dataframe(pd.DataFrame(conflicts), use_container_width=True, hide_index=True)

    if manual_values:
        with st.expander("Administrar datos manuales de esta sesión"):
            manual_labels = _variable_labels()
            manual_variable = st.selectbox(
                "Dato manual que se retirará",
                list(manual_values),
                format_func=lambda value: manual_labels.get(value, value),
                key="inverse-remove-manual-variable",
            )
            if st.button("Retirar dato manual", key="inverse-remove-manual"):
                remaining = dict(st.session_state.get("inverse_manual_values", {}))
                remaining.pop(manual_variable, None)
                st.session_state["inverse_manual_values"] = remaining
                st.session_state.pop("inverse_design_result", None)
                st.rerun()

    st.subheader("2. Datos conocidos y objetivos de diseño")
    st.caption(
        "Los atributos disponibles de los componentes seleccionados se incorporan automáticamente. "
        "Agrega condiciones del sitio, límites OEM verificados, cargas y objetivos de diseño."
    )
    _add_manual_value()

    if known_values:
        labels = _variable_labels()
        rows = []
        for variable_id, record in known_values.items():
            rows.append({
                "Variable": labels.get(variable_id, variable_id),
                "Valor": record.get("value"),
                "Estado": record.get("verification_status", "UNKNOWN"),
                "Origen": record.get("component") or record.get("provenance", {}).get("source") or record.get("record_type") or "Sin referencia",
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No hay datos técnicos cargados. La síntesis no asumirá valores predeterminados.")

    st.subheader("3. Despejes inversos")
    inverse_choices = _render_equation_choices(known_values)
    st.caption(
        "Cuando una ecuación tiene su salida objetivo y una sola entrada desconocida, el motor la despeja automáticamente. "
        "Con varias incógnitas debes escoger explícitamente cuál resolver."
    )

    if st.button("Ejecutar propagación de ingeniería inversa", type="primary", use_container_width=True):
        if conflicts:
            st.error("Ejecución bloqueada: primero resuelve los conflictos entre atributos.")
        else:
            result = run_inverse_design(known_values, inverse_choices)
            st.session_state["inverse_design_result"] = result
            st.rerun()

    result = st.session_state.get("inverse_design_result")
    if result:
        st.divider()
        st.subheader("4. Resultados de síntesis")
        counts = {
            status: sum(item.get("status") == status for item in result["equations"])
            for status in ("PASS", "CANDIDATE", "FAIL", "HOLD")
        }
        cols = st.columns(4)
        for col, status in zip(cols, ("PASS", "CANDIDATE", "FAIL", "HOLD")):
            col.metric(status, counts[status])
        st.caption(
            f"Iteraciones: {result['iterations']} · Ecuaciones examinadas: "
            f"{result['equation_count']} · Variables calculadas/inferidas: "
            f"{len(result['calculated_variables'])}"
        )

        labels = _variable_labels()
        derived_rows = []
        for variable_id in result["calculated_variables"]:
            record = result["values"].get(variable_id, {})
            derived_rows.append({
                "Variable": labels.get(variable_id, variable_id),
                "Valor": record.get("value"),
                "Unidad": record.get("unit") or "—",
                "Estado": record.get("verification_status"),
                "Ecuación": (record.get("provenance") or {}).get("equation_id"),
            })
        if derived_rows:
            st.markdown("**Variables derivadas**")
            st.dataframe(pd.DataFrame(derived_rows), use_container_width=True, hide_index=True)

        requirement_rows = build_component_requirements(result)
        if requirement_rows:
            st.markdown("**Especificaciones derivadas para seleccionar los siguientes componentes**")
            st.dataframe(pd.DataFrame(requirement_rows), use_container_width=True, hide_index=True)

        _render_supplier_search(result)

        equation_rows = []
        for item in result["equations"]:
            equation_rows.append({
                "Ecuación": item.get("equation_id"),
                "Nombre": item.get("title"),
                "Estado": item.get("status"),
                "Salida": item.get("output"),
                "Valor": item.get("value"),
                "Variable despejada": item.get("solve_for"),
                "Datos faltantes": ", ".join(item.get("missing", [])),
                "Diagnóstico": item.get("reason", ""),
            })
        st.markdown("**Auditoría completa de ecuaciones**")
        st.dataframe(pd.DataFrame(equation_rows), use_container_width=True, hide_index=True)
        st.download_button(
            "Exportar resultado de ingeniería inversa JSON",
            json.dumps(result, ensure_ascii=False, indent=2),
            "ng-demo-165-inverse-design-result.json",
            "application/json",
        )

    with st.expander("Activos en HOLD y dispositivos externos pendientes"):
        held_assets = st.session_state.get("inverse_held_assets", [])
        external_queue = st.session_state.get("inverse_external_queue", [])
        if held_assets:
            st.markdown("**Activos excluidos / en HOLD**")
            st.dataframe(pd.DataFrame(held_assets), use_container_width=True, hide_index=True)
        if external_queue:
            st.markdown("**Cola de selección comercial**")
            st.dataframe(
                pd.DataFrame([
                    {
                        "ID": item.get("selection_id"),
                        "Familia": item.get("category"),
                        "Estado": item.get("status"),
                        "Restricciones": "; ".join(item.get("selection_constraints", [])),
                    }
                    for item in external_queue
                ]),
                use_container_width=True,
                hide_index=True,
            )

    st.divider()
    st.subheader("5. Biblioteca completa de ecuaciones")
    st.caption("Se incluyen todas las ecuaciones de la biblioteca de diseño. Las que todavía no tienen ejecutor quedan visibles con su estado real.")
    formulas = get_equation_inventory()
    formula_rows = []
    for formula in formulas:
        inverse_targets = get_inverse_targets(formula["id"])
        formula_rows.append({
            "ID": formula["id"],
            "Dominio": formula["domain"],
            "Ecuación": formula["title"],
            "Expresión": formula["equation"],
            "Entradas": ", ".join(formula.get("inputs", [])),
            "Salida": formula["output"],
            "Estado de implementación": formula.get("implementation_status"),
            "Despejes inversos": ", ".join(inverse_targets) if inverse_targets else "No habilitados",
        })
    st.dataframe(pd.DataFrame(formula_rows), use_container_width=True, hide_index=True)
    st.caption(f"Biblioteca de diseño: {len(formulas)} ecuaciones.")

    st.subheader("6. Catálogo completo de modelos físicos")
    domains = get_model_inventory()
    model_rows = []
    for domain in domains:
        for equation in domain.get("equations", []):
            model_rows.append({
                "Dominio": domain.get("name"),
                "ID": equation.get("id"),
                "Modelo": equation.get("name"),
                "Estado": equation.get("status"),
                "Expresión": equation.get("equation"),
                "Descripción": equation.get("description"),
            })
    st.dataframe(pd.DataFrame(model_rows), use_container_width=True, hide_index=True)
    st.caption(
        f"Catálogo físico: {len(domains)} dominios y {len(model_rows)} formulaciones. "
        "Los modelos parciales o virtuales no se atribuyen a equipos comerciales sin evidencia."
    )
