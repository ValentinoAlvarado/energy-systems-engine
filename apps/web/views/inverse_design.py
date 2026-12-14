from __future__ import annotations

import re
import hashlib
import html
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from energy_engine.catalog.registry import get_attributes
from energy_engine.catalog.public_libraries import (
    PUBLIC_COMPONENT_LIBRARIES,
    load_public_component_library,
    search_public_component_frame,
)
from energy_engine.physics.pv.variable_catalog import get_solar_variables
from energy_engine.selection.candidate_filter import evaluate_component_candidate
from energy_engine.selection.system_validation import evaluate_system_engineering_readiness
from energy_engine.selection.engineering_study_integration import attach_engineering_study_results
from energy_engine.selection.design_constraints import (
    base_design_constraints,
    calculate_series_parallel_totals,
    derive_selected_component_constraints,
    derive_selected_topology_values,
    enumerate_series_parallel_topologies,
    evaluate_design_constraints,
    evaluate_topology_review_gates,
    validate_component_quantity_topology,
)
from energy_engine.selection.inverse_design import (
    build_component_requirements,
    get_equation_inventory,
    get_inverse_targets,
    get_model_inventory,
    merge_design_inputs,
    run_inverse_design,
)
from apps.web.components.streamlit_tables import build_streamlit_dataframe

from energy_engine.sourcing.supplier_search import (
    SupplierCredentials,
    build_parametric_search_query,
    evaluate_candidate_constraints,
    provider_status,
    search_mouser,
    search_mouser_part_number,
    search_nexar,
    search_digikey,
)

_REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
_BASELINE_PATH = _REPOSITORY_ROOT / "data" / "reference_cases" / "ng-demo-165" / "device_selection_baseline.json"
_ENGINEERING_RULES_PATH = _REPOSITORY_ROOT / "data" / "reference_cases" / "ng-demo-165" / "engineering_rules.json"

_COMPONENT_TYPE_BY_ASSET = {
    "pv_module": "pv_module",
    "solar_charge_controller_mppt": "mppt_controller",
    "battery": "battery",
    "inverter_dc_ac": "inverter",
    "ac_energy_meter": "ac_meter",
    "electrical_load": "electrical_load",
    "cable": "cable",
    "dc_fuse": "dc_fuse",
    "circuit_breaker": "circuit_breaker",
    "disconnect_switch": "disconnect_switch",
    "busbar": "busbar",
    "distribution_board": "distribution_board",
    "grounding_conductor": "grounding_conductor",
    "terminal_block": "terminal_block",
}
_ATTRIBUTE_MAP = {
    "maximum_power_w": ("maximum_power_w", "W"),
    "nominal_voltage_v": ("battery_voltage_nominal_v", "V"),
    "nominal_capacity_ah": ("capacity_ah", "Ah"),
    "continuous_ac_power_w": ("inverter_continuous_power_w", "W"),
    "surge_ac_power_w": ("inverter_surge_power_w", "W"),
    "rated_power_w": ("rated_power_w", "W"),
    "ac_voltage_v": ("ac_voltage_v", "V"),
}
_ROLE_SLOTS = (
    # 01 · Generación FV.
    ("Módulo fotovoltaico", "pv_module", "pv_module"),
    # 02 · Circuito FV DC hasta el MPPT.
    ("Cable FV DC", "cable", "pv_cabling"),
    ("Conectores FV compatibles", "connector", "power_connectors"),
    ("Fusible gPV de string (si aplica)", "dc_fuse", "pv_string_fuse"),
    ("Caja combinadora (si hay strings paralelos)", "combiner_box", "pv_combiner"),
    ("Seccionador FV DC", "disconnect_switch", "pv_disconnect"),
    ("SPD FV DC (según evaluación)", "spd", "surge_protection_dc"),
    ("Controlador MPPT", "mppt_controller", "mppt_controller"),
    # 03 · Almacenamiento y distribución DC.
    ("Banco de baterías / BESS", "battery", "battery_bank"),
    ("BMS externo (solo si no está integrado)", "bms", "external_bms"),
    ("Fusible rápido principal DC (lado de batería)", "dc_fuse", "battery_main_fuse"),
    ("Interruptor automático DC principal 2P", "circuit_breaker", "battery_main_breaker"),
    ("Seccionador de batería DC", "disconnect_switch", "battery_disconnect"),
    ("Barra colectora DC", "busbar", "dc_busbar"),
    ("Cable batería–barra/inversor DC", "cable", "battery_dc_cabling"),
    # 04 · Conversión DC/AC y distribución.
    ("Inversor DC/AC", "inverter", "inverter_main"),
    ("Tablero de distribución AC", "distribution_board", "ac_distribution_board"),
    ("Interruptor automático por circuito", "circuit_breaker", "circuit_breaker"),
    ("Protección diferencial / residual (según esquema)", "rcd", "residual_current_protection"),
    ("SPD AC (según evaluación)", "spd", "surge_protection_ac"),
    ("Cableado de salida AC", "cable", "ac_cabling"),
    ("Carga eléctrica principal", "electrical_load", "electrical_load"),
    ("Motor eléctrico AC (si existe)", "ac_motor", "ac_motor"),
    ("Bomba (si existe)", "pump", "pump"),
    ("Transformador AC (si la interfaz lo requiere)", "transformer", "transformer"),
    # 05 · Medición y supervisión del sistema.
    ("Medidor de energía AC", "ac_meter", "ac_meter"),
    ("Medidor de energía DC (si se justifica)", "dc_meter", "dc_meter"),
    ("Transformador de corriente (TC)", "current_transformer", "current_transformer"),
    ("Sensor de irradiancia POA", "irradiance_sensor", "irradiance_sensor"),
    ("Sensor de temperatura", "temperature_sensor", "temperature_sensor"),
    ("EMS / controlador de energía", "energy_controller", "energy_controller"),
    ("Pasarela industrial (solo si se requiere)", "industrial_iot_gateway", "industrial_iot_gateway"),
    # 06 · Red PE paralela a los conductores activos.
    ("Barra de protección PE", "protective_earth_bar", "protective_earth_bar"),
    ("Conductor de protección PE", "grounding_conductor", "grounding_conductor"),
    ("Uniones equipotenciales", "protective_bonding_kit", "protective_bonding_kit"),
    ("Electrodo de puesta a tierra (según esquema)", "earth_electrode", "earth_electrode"),
    # 07 · Terminaciones.
    ("Borneras / terminales", "terminal_block", "terminal_blocks"),
)
_ROLE_STAGE_BY_SLOT = {
    "pv_module": "pv_generation",
    "pv_cabling": "pv_dc", "power_connectors": "pv_dc",
    "pv_string_fuse": "pv_dc", "pv_combiner": "pv_dc",
    "pv_disconnect": "pv_dc", "surge_protection_dc": "pv_dc",
    "mppt_controller": "pv_dc",
    "battery_bank": "bess_dc", "external_bms": "bess_dc",
    "battery_main_fuse": "bess_dc", "battery_main_breaker": "bess_dc", "battery_disconnect": "bess_dc",
    "dc_busbar": "bess_dc", "battery_dc_cabling": "bess_dc",
    "inverter_main": "ac_distribution", "ac_distribution_board": "ac_distribution",
    "circuit_breaker": "ac_distribution", "residual_current_protection": "ac_distribution",
    "surge_protection_ac": "ac_distribution", "ac_cabling": "ac_distribution",
    "electrical_load": "ac_distribution", "ac_motor": "ac_distribution",
    "pump": "ac_distribution", "transformer": "ac_distribution",
    "ac_meter": "measurement_control", "dc_meter": "measurement_control",
    "current_transformer": "measurement_control", "irradiance_sensor": "measurement_control",
    "temperature_sensor": "measurement_control", "energy_controller": "measurement_control",
    "industrial_iot_gateway": "measurement_control",
    "protective_earth_bar": "protective_earth", "grounding_conductor": "protective_earth",
    "protective_bonding_kit": "protective_earth", "earth_electrode": "protective_earth",
    "terminal_blocks": "accessories",
}
_ROLE_EMPTY_CONTEXT = {
    "battery_main_fuse": ("info", "Equipo seleccionado: Eaton TJN100 Class T very-fast-acting 100 A + bloque TM30100-1CR vigente. Relación de dimensionamiento 2.00× respecto de la corriente DC calculada del IP500-12-Plus; ubicación ≤150 mm desde el borne positivo."),
    "external_bms": ("info", "No requiere BMS externo: la Victron Lithium SuperPack NG BAT512110740 integra protecciones. Su puerto EFS M12 es una señal externa de hasta 250 mA, no CAN/Modbus; se reserva para integración de supervisión/interbloqueo fuera de este BOM de potencia."),
    "pv_string_fuse": ("info", "No se instala fusible gPV de string en la configuración 1S1P: no hay strings paralelos que aporten corriente inversa. Revaluar si aumenta Np y contrastar con el fusible serie máximo del módulo."),
    "pv_combiner": ("info", "No se requiere caja combinadora para el único string 1S1P actual."),
    "surge_protection_dc": ("info", "SPD FV DC no se incorpora al banco interior 1S1P; su necesidad depende de longitud expuesta, riesgo de rayo, esquema de tierra y norma de la instalación final."),
    "surge_protection_ac": ("info", "SPD AC no se incorpora al banco aislado; evaluar para instalación de campo según sobretensiones, tierra y coordinación."),
    "residual_current_protection": ("info", "No se fuerza un RCD genérico sobre la salida flotante del IPower-Plus. Determinar medida de protección compatible con la topología IT/salida aislada antes de conectar cargas externas."),
    "earth_electrode": ("info", "Banco interior: usar el PE de la instalación de laboratorio comprobado. Un electrodo independiente solo se diseña tras definir TT/TN/IT, resistividad y medición de RA."),
    "pv_disconnect": ("info", "Equipo seleccionado: IMO SI32-PEL64R-2, seccionador fotovoltaico DC-PV1 2P, IP66/67 y bloqueable; rating DC-PV1 mínimo 13 A a 1000 V, frente a Isc×1.25=11.44 A del string."),
    "power_connectors": ("warning", "Falta confirmar en la etiqueta del CSUN165-36M el fabricante/tipo exacto del conector de salida y comprar la pareja compatible; no mezclar conectores visualmente parecidos."),
    "grounding_conductor": ("info", "Equipo seleccionado: LAPP H07V-K 1×4 mm² verde/amarillo, artículo 4520003. Cumple el mínimo OEM de 4 mm² del IPower-Plus; conectar chasis a PE del banco y mantener N sin unión a PE."),
    "terminal_blocks": ("info", "Equipo seleccionado: Cembre CCS16-M6 para borne del inversor y CCS16-M8 para borne M8 de batería, cable de 16 mm². Usar matriz de crimpado Cembre correspondiente."),
}
_ROLE_STAGE_LABELS = {
    "pv_generation": ("01 · Generación fotovoltaica", "Definir Ns/Np y la envolvente eléctrica del generador."),
    "pv_dc": ("02 · Circuito FV DC y MPPT", "Cableado, conectividad, protección condicional, aislamiento y límites de entrada del MPPT."),
    "bess_dc": ("03 · BESS y distribución DC", "Batería/BMS, fusible principal, aislamiento, barras y ramal de potencia al inversor."),
    "ac_distribution": ("04 · Conversión y distribución AC", "Inversor, tablero, protección por circuito, alimentadores y cargas."),
    "measurement_control": ("05 · Medición y supervisión", "Instrumentación en fronteras eléctricas y variables del emplazamiento."),
    "protective_earth": ("06 · Red PE y equipotencialidad", "Red de protección paralela a los conductores activos; no es neutro ni negativo DC."),
    "accessories": ("07 · Terminaciones e integración", "Terminales y accesorios compatibles con conductores, equipos y envolventes."),
}


# Publicly browsable international product directories. These links do not imply bulk-data rights.
_ENF_PUBLIC_DIRECTORY_BY_COMPONENT = {
    "pv_module": (
        "https://www.enfsolar.com/pv/panel",
        "Directorio ENF de paneles FV",
    ),
    "inverter": (
        "https://www.enfsolar.com/pv/inverter",
        "Directorio ENF de inversores solares",
    ),
    "hybrid_inverter": (
        "https://www.enfsolar.com/pv/inverter",
        "Directorio ENF de inversores solares",
    ),
    "battery": (
        "https://www.enfsolar.com/pv/storage-system",
        "Directorio ENF de almacenamiento",
    ),
    "mppt_controller": (
        "https://www.enfsolar.com/pv/installation-accessories?type=charge_controllers",
        "Directorio ENF de controladores de carga",
    ),
    "dc_fuse": (
        "https://www.enfsolar.com/pv/installation-accessories?type=fuses",
        "Directorio ENF de accesorios y protecciones",
    ),
    "connector": (
        "https://www.enfsolar.com/pv/installation-accessories?type=connectors",
        "Directorio ENF de conectores",
    ),
    "cable": (
        "https://www.enfsolar.com/pv/installation-accessories?type=cables",
        "Directorio ENF de cables",
    ),
    "combiner_box": (
        "https://www.enfsolar.com/pv/installation-accessories?type=combiner_boxes",
        "Directorio ENF de cajas combinadoras",
    ),
}

# Roles visible in the first pass; all other BOM roles remain available on demand.
_CORE_ROLE_SLOT_IDS = frozenset({
    "pv_module",
    "pv_disconnect",
    "mppt_controller",
    "battery_bank",
    "inverter_main",
    "electrical_load",
    "ac_meter",
    "pv_cabling",
    "battery_dc_cabling",
    "battery_main_fuse",
    "battery_main_breaker",
    "battery_disconnect",
    "dc_busbar",
    "ac_distribution_board",
    "grounding_conductor",
    "terminal_blocks",
    "ac_cabling",
    "circuit_breaker",
})

_SLOT_SUPPLIER_FAMILY = {
    "pv_module": "Módulo fotovoltaico",
    "mppt_controller": "Controlador MPPT",
    "battery_bank": "Batería LiFePO4",
    "external_bms": "BMS externo",
    "inverter_main": "Inversor DC/AC",
    "ac_meter": "Medidor de energía AC",
    "dc_meter": "Medidor de energía DC",
    "current_transformer": "Transformador de corriente",
    "irradiance_sensor": "Sensor de irradiancia",
    "temperature_sensor": "Sensor de temperatura",
    "energy_controller": "Controlador EMS",
    "industrial_iot_gateway": "Pasarela IoT industrial",
    "electrical_load": "Carga eléctrica",
    "ac_motor": "Motor eléctrico AC",
    "pump": "Bomba eléctrica",
    "transformer": "Transformador de potencia",
    "rs485_mppt": "Interfaz RS-485 aislada",
    "rs485_ac_meter": "Interfaz RS-485 aislada",
    "rs485_bms": "Interfaz RS-485 aislada",
    "aux_dc_dc": "Convertidor DC/DC 12.8 V a 5 V",
    "aux_dc_protection": "Protección de entrada DC auxiliar",
    "aux_reverse_tvs": "Protección de polaridad inversa / TVS DC",
    "aux_emi_filter": "Filtro EMI DC",
    "aux_branch_fuse": "Fusible DC rama auxiliar",
    "pv_string_fuse": "Fusible de string FV",
    "battery_main_fuse": "Fusible DC de batería",
    "battery_main_breaker": "Interruptor automático DC batería",
    "rs485_isolated_power": "Convertidor DC/DC aislado RS-485",
    "rs485_esd_mppt": "Protección ESD RS-485",
    "rs485_esd_ac_meter": "Protección ESD RS-485",
    "rs485_esd_bms": "Protección ESD RS-485",
    "pv_disconnect": "Seccionador FV DC",
    "battery_disconnect": "Seccionador de batería DC",
    "earth_electrode": "Electrodo de puesta a tierra",
    "pv_combiner": "Caja combinadora FV",
    "pv_cabling": "Cable FV DC",
    "battery_dc_cabling": "Cable DC batería",
    "ac_cabling": "Cable AC salida",
    "dc_busbar": "Barra colectora DC",
    "ac_distribution_board": "Tablero de distribución AC",
    "circuit_breaker": "Interruptor automático AC",
    "surge_protection_dc": "Protector contra sobretensiones DC",
    "surge_protection_ac": "Protector contra sobretensiones AC",
    "residual_current_protection": "Interruptor diferencial AC",
    "power_connectors": "Conector eléctrico",
    "terminal_blocks": "Bornera / terminal",
    "communication_harness": "Cable de comunicaciones RS-485",
    "rs485_termination": "Terminación RS-485",
    "carrier_board": "Placa portadora electrónica",
    "electronic_enclosure": "Envolvente electrónica",
    "protective_earth_bar": "Barra PE / tierra",
    "grounding_conductor": "Conductor PE",
    "protective_bonding_kit": "Kit de unión equipotencial",
    "battery_disconnect": "Seccionador de batería DC",
    "earth_electrode": "Electrodo de puesta a tierra",
}

_VERIFICATION_OPTIONS = [
    "USER_DECLARED",
    "UNVERIFIED_CANDIDATE",
    "VERIFIED_FROM_SOURCE",
    "VERIFIED_EXPERIMENTALLY",
    "MEASURED",
    "VERIFIED_NORMATIVE_SOURCE",
]


SUPPLIER_FAMILY_COMPONENT_TYPES = {
    "Módulo fotovoltaico": "pv_module",
    "Controlador MPPT": "mppt_controller",
    "Batería LiFePO4": "battery",
    "BMS externo": "bms",
    "Inversor DC/AC": "inverter",
    "Medidor de energía AC": "ac_meter",
    "Medidor de energía DC": "dc_meter",
    "Transformador de corriente": "current_transformer",
    "Sensor de irradiancia": "irradiance_sensor",
    "Sensor de temperatura": "temperature_sensor",
    "Controlador EMS": "energy_controller",
    "Pasarela IoT industrial": "industrial_iot_gateway",
    "Carga eléctrica": "electrical_load",
    "Motor eléctrico AC": "ac_motor",
    "Bomba eléctrica": "pump",
    "Transformador de potencia": "transformer",
    "Interfaz RS-485 aislada": "rs485_transceiver",
    "Convertidor DC/DC 12.8 V a 5 V": "dc_dc_converter",
    "Protección de entrada DC auxiliar": "dc_input_protection",
    "Protección de polaridad inversa / TVS DC": "dc_input_protection",
    "Filtro EMI DC": "emi_filter",
    "Fusible DC rama auxiliar": "dc_fuse",
    "Fusible de string FV": "dc_fuse",
    "Fusible DC de batería": "dc_fuse",
    "Interruptor automático DC batería": "circuit_breaker",
    "Convertidor DC/DC aislado RS-485": "isolated_dc_dc_converter",
    "Protección ESD RS-485": "rs485_esd_protection",
    "Seccionador FV DC": "disconnect_switch",
    "Caja combinadora FV": "combiner_box",
    "Cable FV DC": "cable",
    "Cable DC batería": "cable",
    "Cable AC salida": "cable",
    "Barra colectora DC": "busbar",
    "Tablero de distribución AC": "distribution_board",
    "Interruptor automático AC": "circuit_breaker",
    "Protector contra sobretensiones DC": "spd",
    "Protector contra sobretensiones AC": "spd",
    "Interruptor diferencial AC": "rcd",
    "Conector eléctrico": "connector",
    "Bornera / terminal": "terminal_block",
    "Cable de comunicaciones RS-485": "communication_cable",
    "Terminación RS-485": "rs485_termination_network",
    "Placa portadora electrónica": "carrier_board",
    "Envolvente electrónica": "electronic_enclosure",
    "Barra PE / tierra": "protective_earth_bar",
    "Conductor PE": "grounding_conductor",
    "Kit de unión equipotencial": "protective_bonding_kit",
    "Seccionador de batería DC": "disconnect_switch",
    "Electrodo de puesta a tierra": "earth_electrode",
    "Otro componente": None,
}
FAMILY_REQUIREMENT_VARIABLES = {
    "Módulo fotovoltaico": {"pv_dc_power_estimate_w", "series_module_count", "parallel_string_count", "string_voc_cold_v"},
    "Controlador MPPT": {"string_voc_cold_v", "string_vmp_hot_v", "array_isc_a", "pv_dc_power_estimate_w", "mppt_battery_charge_current_a"},
    "Batería LiFePO4": {"battery_bank_nominal_energy_kwh", "inverter_dc_current_continuous_a", "inverter_dc_current_surge_a", "mppt_battery_charge_current_a"},
    "BMS externo": {"inverter_dc_current_surge_a", "inverter_surge_duration_s"},
    "Inversor DC/AC": {"inverter_dc_current_continuous_a", "inverter_dc_current_surge_a", "battery_terminal_voltage_under_load_min_v"},
    "Medidor de energía AC": {"ac_active_power_w"},
    "Medidor de energía DC": {"pv_dc_power_estimate_w"},
    "Transformador de corriente": {"design_current_a"},
    "Sensor de irradiancia": {"irradiance_w_m2"},
    "Sensor de temperatura": {"ambient_temperature_c", "operating_cell_temperature_c"},
    "Controlador EMS": set(),
    "Pasarela IoT industrial": set(),
    "Carga eléctrica": {"ac_load_power_w", "load_surge_power_required_w"},
    "Motor eléctrico AC": {"motor_input_power_w", "starting_current_a"},
    "Bomba eléctrica": {"motor_input_power_w", "pump_flow_m3_h", "pump_head_m"},
    "Transformador de potencia": {"primary_voltage_v", "secondary_voltage_v"},
    "Interfaz RS-485 aislada": set(),
    "Convertidor DC/DC 12.8 V a 5 V": {"battery_voltage_range_min_v", "battery_voltage_range_max_v"},
    "Protección de entrada DC auxiliar": {"battery_voltage_range_max_v"},
    "Filtro EMI DC": set(),
    "Fusible DC de batería": {"inverter_dc_current_continuous_a", "inverter_dc_current_surge_a"},
    "Interruptor automático DC batería": {"battery_voltage_range_max_v", "inverter_dc_current_continuous_a"},
    "Seccionador de batería DC": {"battery_voltage_range_max_v", "inverter_dc_current_continuous_a", "mppt_battery_charge_current_a"},
    "Electrodo de puesta a tierra": set(),
    "Seccionador FV DC": {"string_voc_cold_v", "pv_design_current_a"},
    "Caja combinadora FV": {"string_voc_cold_v", "pv_design_current_a", "parallel_string_count"},
    "Cable fotovoltaico DC": {"pv_design_current_a", "dc_voltage_drop_v", "corrected_ampacity_a"},
    "Barra colectora DC": {"inverter_dc_current_continuous_a", "inverter_dc_current_surge_a"},
    "Interruptor automático AC": {"ac_active_power_w"},
    "Protector contra sobretensiones DC": {"string_voc_cold_v"},
    "Interruptor diferencial AC": set(),
    "Conector fotovoltaico": {"pv_design_current_a", "string_voc_cold_v"},
    "Bornera / terminal": set(),
    "Cable de comunicaciones RS-485": set(),
    "Terminación RS-485": set(),
    "Placa portadora electrónica": set(),
    "Envolvente electrónica": set(),
    "Otro componente": set(),
}
FAMILY_CANDIDATE_RULES = {
    "Módulo fotovoltaico": [],
    "Controlador MPPT": [
        ("pv_input_voltage_max_v", "string_voc_cold_v", ">="),
        ("pv_short_circuit_current_max_a", "array_isc_a", ">="),
        ("charge_current_max_a", "mppt_battery_charge_current_a", ">="),
        ("mppt_voltage_min_v", "string_vmp_hot_v", "<="),
        ("mppt_voltage_max_v", "string_vmp_hot_v", ">="),
    ],
    "Batería LiFePO4": [],
    "BMS externo": [
        ("bms_current_max_a", "inverter_dc_current_surge_a", ">="),
    ],
    "Inversor DC/AC": [
        ("ac_output_power_w", "ac_load_power_w", ">="),
        ("surge_power_w", "load_surge_power_required_w", ">="),
        ("inverter_surge_duration_s", "load_surge_duration_required_s", ">="),
        ("dc_input_voltage_min_v", "battery_terminal_voltage_under_load_min_v", "<="),
        ("dc_input_voltage_max_v", "battery_voltage_range_max_v", ">="),
    ],
    "Convertidor DC/DC 12.8 V a 5 V": [
        ("dc_input_voltage_min_v", "battery_voltage_range_min_v", "<="),
        ("dc_input_voltage_max_v", "battery_voltage_range_max_v", ">="),
        ("dc_output_current_max_a", "auxiliary_5v_current_required_a", ">="),
    ],
    "Convertidor DC/DC aislado RS-485": [],
    "Protección de entrada DC auxiliar": [
        ("rated_voltage_v", "battery_voltage_range_max_v", ">="),
    ],
    "Protección de polaridad inversa / TVS DC": [
        ("rated_voltage_v", "battery_voltage_range_max_v", ">="),
    ],
    "Filtro EMI DC": [],
    "Fusible DC rama auxiliar": [],
    "Fusible de string FV": [
        ("rated_voltage_v", "string_voc_cold_v", ">="),
        ("rated_current_a", "pv_design_current_a", ">="),
    ],
    "Fusible DC de batería": [
        ("rated_current_a", "inverter_dc_current_continuous_a", ">="),
        ("rated_voltage_v", "battery_voltage_range_max_v", ">="),
    ],
    "Protección ESD RS-485": [],
    "Seccionador FV DC": [
        ("rated_voltage_v", "string_voc_cold_v", ">="),
        ("rated_current_a", "pv_design_current_a", ">="),
    ],
    # La rama de batería requiere calcular su envolvente real de carga/descarga;
    # no se filtra usando un pico sin duración ni un umbral comercial arbitrario.
    "Seccionador de batería DC": [],
    "Electrodo de puesta a tierra": [],
    "Caja combinadora FV": [
        ("rated_voltage_v", "string_voc_cold_v", ">="),
        ("rated_current_a", "pv_design_current_a", ">="),
    ],
    "Cable FV DC": [
        ("cable_ampacity_a", "pv_design_current_a", ">="),
    ],
    "Cable DC batería": [
        ("cable_ampacity_a", "inverter_dc_current_continuous_a", ">="),
    ],
    "Cable AC salida": [
        ("rated_voltage_v", "ac_voltage_v", ">="),
    ],
    "Barra colectora DC": [
        ("rated_current_a", "inverter_dc_current_continuous_a", ">="),
    ],
    "Tablero de distribución AC": [
        ("rated_voltage_v", "ac_voltage_v", ">="),
    ],
    "Interruptor automático AC": [
        ("rated_voltage_v", "ac_voltage_v", ">="),
    ],
    "Protector contra sobretensiones DC": [
        ("continuous_operating_voltage_uc_v", "string_voc_cold_v", ">="),
    ],
    "Protector contra sobretensiones AC": [
        ("continuous_operating_voltage_uc_v", "ac_voltage_v", ">="),
    ],
    "Interruptor diferencial AC": [],
    "Conector eléctrico": [],
    "Bornera / terminal": [],
    "Cable de comunicaciones RS-485": [],
    "Terminación RS-485": [],
    "Placa portadora electrónica": [],
    "Envolvente electrónica": [],
    "Barra PE / tierra": [],
    "Conductor PE": [],
    "Kit de unión equipotencial": [],
    "Medidor de energía AC": [],
    "Medidor de energía DC": [],
    "Transformador de corriente": [],
    "Sensor de irradiancia": [],
    "Sensor de temperatura": [],
    "Controlador EMS": [],
    "Pasarela IoT industrial": [],
    "Carga eléctrica": [],
    "Motor eléctrico AC": [],
    "Bomba eléctrica": [],
    "Transformador de potencia": [],
    "Interfaz RS-485 aislada": [],
}

FAMILY_REQUIRED_VARIABLES = {
    "Módulo fotovoltaico": [
        "pv_dc_power_estimate_w", "series_module_count", "parallel_string_count",
        "design_cell_temperature_c", "maximum_cell_temperature_c",
    ],
    "Controlador MPPT": [
        "string_voc_cold_v", "array_isc_a", "string_vmp_hot_v",
        "mppt_battery_charge_current_a", "battery_charge_voltage_target_v",
    ],
    "Batería LiFePO4": [
        "battery_bank_nominal_energy_kwh", "battery_modules_series_count",
        "battery_strings_parallel_count", "inverter_dc_current_continuous_a", "mppt_battery_charge_current_a", "battery_voltage_range_min_v",
        "battery_voltage_range_max_v",
    ],
    "Inversor DC/AC": [
        "ac_load_power_w", "load_surge_power_required_w",
        "load_surge_duration_required_s", "battery_terminal_voltage_under_load_min_v",
        "battery_voltage_range_max_v",
    ],
    "Convertidor DC/DC 12.8 V a 5 V": [
        "battery_voltage_range_min_v", "battery_voltage_range_max_v",
        "auxiliary_5v_current_required_a",
    ],
    "Convertidor DC/DC aislado RS-485": [
        "battery_voltage_range_min_v", "battery_voltage_range_max_v",
        "galvanic_isolation_voltage_v",
    ],
    "Interfaz RS-485 aislada": [
        "logic_voltage_v", "rs485_transceiver_channel_count", "data_rate_mbps",
        "galvanic_isolation_voltage_v", "rs485_common_mode_min_v",
        "rs485_common_mode_max_v",
    ],
    "Protección ESD RS-485": [
        "esd_contact_discharge_kv", "esd_air_discharge_kv",
        "surge_line_to_ground_kv", "signal_capacitance_pf",
    ],
    "Fusible DC rama auxiliar": [
        "battery_voltage_range_max_v", "auxiliary_dc_input_current_required_a",
        "auxiliary_branch_fault_current_ka",
    ],
    "Filtro EMI DC": [
        "battery_voltage_range_max_v", "auxiliary_dc_input_current_required_a",
        "filter_attenuation_db",
    ],
    "Interruptor diferencial AC": [
        "ac_voltage_v", "phase_count", "residual_current_trip_ma",
    ],
    "Seccionador de batería DC": [
        "battery_voltage_range_max_v", "inverter_dc_current_continuous_a",
        "mppt_battery_charge_current_a",
    ],
    "Interruptor automático DC batería": [
        "battery_voltage_range_max_v", "inverter_dc_current_continuous_a",
    ],
    # RA is a measured installation outcome, not an OEM catalogue field.
    "Electrodo de puesta a tierra": [],
    # These are material attributes, not derived project variables; keep them in the component attribute catalog.
    "Barra PE / tierra": [],
    "Conductor PE": [],
    "Kit de unión equipotencial": [],
    "Conector eléctrico": ["rated_current_a", "rated_voltage_v", "connector_type"],
    "Bornera / terminal": ["rated_current_a", "rated_voltage_v", "terminal_pitch_mm"],
    "Cable de comunicaciones RS-485": ["conductor_cross_section_mm2", "cable_ampacity_a"],
    "Terminación RS-485": ["rs485_termination_resistance_ohm"],
    "Envolvente electrónica": [
        "ingress_protection_ip", "operating_temperature_min_c",
        "operating_temperature_max_c",
    ],
    "Medidor de energía AC": ["ac_voltage_v", "phase_count", "rated_current_a"],
}





def _flatten_product_fields(value: Any, prefix: str = "") -> list[tuple[str, str]]:
    """Flatten every provider field into label/value pairs for the compact product card."""
    rows: list[tuple[str, str]] = []
    if isinstance(value, dict):
        for key in sorted(value):
            nested = f"{prefix}.{key}" if prefix else str(key)
            rows.extend(_flatten_product_fields(value[key], nested))
    elif isinstance(value, (list, tuple)):
        for index, nested_value in enumerate(value):
            rows.extend(_flatten_product_fields(nested_value, f"{prefix}[{index}]"))
    elif value is not None:
        if isinstance(value, (str, int, float, bool)):
            rendered = str(value)
        else:
            rendered = json.dumps(value, ensure_ascii=False, default=str)
        rows.append((prefix or "value", rendered))
    return rows


def _component_matches_role(
    component: dict[str, Any],
    *,
    component_type: str,
    slot_id: str,
) -> bool:
    """Only offer parts that are declared applicable to this physical circuit role."""
    scoped_slots = component.get("applicable_slots") or []
    if component_type == "cable":
        # An unscoped cable must not silently be reused in PV, battery or AC circuits.
        return slot_id in scoped_slots
    return not scoped_slots or slot_id in scoped_slots


def _component_label(component: dict[str, Any]) -> str:
    manufacturer = component.get("manufacturer") or "Fabricante no indicado"
    model = component.get("model") or "Modelo no indicado"
    category = component.get("category") or component.get("component_type_id") or "Componente"
    return f"{manufacturer} · {model} [{category}]"


_CONNECTIVITY_RELEVANT_TYPES = frozenset({
    "mppt_controller", "battery", "inverter", "hybrid_inverter", "bms",
    "ac_meter", "dc_meter", "energy_controller", "industrial_iot_gateway",
})


def _connectivity_evidence_verified(profile: dict[str, Any]) -> bool:
    status = profile.get("verification_status")
    if status == "VERIFIED_FROM_SOURCE":
        return bool(
            profile.get("source_reference")
            and profile.get("source_revision")
            and profile.get("source_location")
            and profile.get("evidence_text")
        )
    if status == "VERIFIED_EXPERIMENTALLY":
        return bool(profile.get("source_reference") and profile.get("evidence_text"))
    return False


def _connectivity_profile_state(profile: dict[str, Any]) -> str:
    implementation = profile.get("implementation_status", "UNKNOWN")
    verified = _connectivity_evidence_verified(profile)
    usable_interface = bool(
        profile.get("protocol")
        and (profile.get("physical_layer") or profile.get("connector"))
    )
    telemetry_exposed = bool(
        profile.get("telemetry_points")
        or "telemetry_read" in (profile.get("capabilities") or [])
    )
    if implementation == "INTEGRATED":
        return "NATIVA_VERIFICADA" if verified and usable_interface and telemetry_exposed else "NATIVA_HOLD"
    if implementation == "OPTIONAL_MODULE":
        return "MÓDULO_OPCIONAL_VERIFICADO" if verified else "MÓDULO_OPCIONAL_HOLD"
    if implementation == "GATEWAY_REQUIRED":
        return "GATEWAY_COMERCIAL_REQUERIDO" if verified else "GATEWAY_HOLD"
    if implementation == "NOT_SUPPORTED":
        return "NO_SOPORTADA_VERIFICADA" if verified else "NO_SOPORTADA_HOLD"
    return "HOLD_SIN_CONFIRMAR"

def _component_connectivity_summary(component: dict[str, Any]) -> str:
    profiles = component.get("connectivity_profiles") or []
    if not profiles:
        ports = [
            item for item in component.get("ports", [])
            if item.get("protocol") or item.get("physical_layer")
            or str(item.get("medium") or "").casefold() in {"communication", "communications"}
        ]
        if ports:
            interfaces = ", ".join(
                str(item.get("protocol") or item.get("physical_layer") or item.get("name"))
                for item in ports[:3]
            )
            return f"Interfaz declarada ({interfaces}); evidencia IoT pendiente · HOLD."
        return "Conectividad nativa sin documentar · HOLD."
    summaries = []
    for profile in profiles[:3]:
        interface = profile.get("interface_name") or "Interfaz sin identificar"
        protocol = profile.get("protocol")
        state = _connectivity_profile_state(profile)
        summaries.append(f"{interface}{' / ' + protocol if protocol else ''} · {state}")
    if len(profiles) > 3:
        summaries.append(f"+{len(profiles) - 3} interfaces")
    return "Conectividad comercial: " + " | ".join(summaries)


def _render_native_connectivity_summary(
    selected_components: dict[str, dict[str, Any]],
    required: bool = False,
) -> str:
    rows: list[dict[str, Any]] = []
    equipment_gates: list[str] = []
    for slot_id, component in selected_components.items():
        component_type = component.get("component_type_id")
        profiles = component.get("connectivity_profiles") or []
        relevant = component_type in _CONNECTIVITY_RELEVANT_TYPES
        if not profiles:
            if relevant:
                rows.append({
                    "Equipo": _component_label(component),
                    "Interfaz": "No declarada",
                    "Protocolo": "—",
                    "Integración OEM": "Sin registro",
                    "Funciones": "—",
                    "Telemetría": "—",
                    "Evidencia": "No aportada",
                    "Estado": "HOLD",
                    "Rol": slot_id,
                })
                equipment_gates.append("HOLD")
            continue
        for profile in profiles:
            state = _connectivity_profile_state(profile)
            rows.append({
                "Equipo": _component_label(component),
                "Interfaz": profile.get("interface_name"),
                "Protocolo": profile.get("protocol") or "No especificado",
                "Integración OEM": profile.get("implementation_status"),
                "Funciones": ", ".join(profile.get("capabilities", [])) or "No especificadas",
                "Telemetría": ", ".join(profile.get("telemetry_points", [])) or "No especificada",
                "Evidencia": (
                    f"{profile.get('source_reference') or '—'} · "
                    f"{profile.get('source_location') or 'ubicación pendiente'}"
                ),
                "Estado": state,
                "Rol": slot_id,
            })
        if relevant:
            states = [_connectivity_profile_state(item) for item in profiles]
            if "NATIVA_VERIFICADA" in states:
                equipment_gates.append("PASS")
            elif states and all(item == "NO_SOPORTADA_VERIFICADA" for item in states):
                equipment_gates.append("FAIL")
            else:
                equipment_gates.append("HOLD")

    with st.expander(
        "Conectividad IoT declarada por los fabricantes · perfiles por MPN",
        expanded=required,
    ):
        st.caption(
            "La conectividad se atribuye al equipo comercial exacto. Se distinguen puertos integrados, "
            "tarjetas opcionales y gateways requeridos. La falta de evidencia nunca se convierte en PASS."
        )
        if rows:
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        else:
            st.info(
                "Selecciona equipos comerciales y registra sus interfaces OEM en "
                "Catálogo de componentes → Conectividad IoT nativa."
            )
        if required:
            overall = (
                "FAIL" if "FAIL" in equipment_gates
                else "HOLD" if not equipment_gates or "HOLD" in equipment_gates
                else "PASS"
            )
            c1, c2, c3 = st.columns(3)
            c1.metric("Conectividad exigida", overall)
            c2.metric("Equipos activos evaluados", len(equipment_gates))
            c3.metric("Equipos con perfil verificado", equipment_gates.count("PASS"))
            if overall == "FAIL":
                st.error("Al menos un equipo declara, con evidencia, que no soporta conectividad nativa.")
            elif overall == "HOLD":
                st.warning(
                    "La exigencia IoT sigue en HOLD: falta evidencia OEM o se requiere "
                    "una opción/gateway comercial."
                )
            else:
                st.success("Todos los equipos activos exigidos disponen de conectividad integrada verificada.")
        else:
            st.caption(
                "Modo informativo: activa el requisito de conectividad nativa para exigir PASS "
                "en los equipos activos."
            )
    if not required:
        return "INFORMATIVO"
    if "FAIL" in equipment_gates:
        return "FAIL"
    if not equipment_gates or "HOLD" in equipment_gates:
        return "HOLD"
    return "PASS"


def _seed_reference_case() -> tuple[int, int]:
    """Seed NG-DEMO-165 and safely enrich existing project records with new reference metadata."""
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
        component_type = _COMPONENT_TYPE_BY_ASSET.get(asset.get("category"))
        declared_ratings = asset.get("declared_project_rating") or {}
        visual = asset.get("visual") or {}

        component = components.get(component_id)
        if component is None:
            component = {
                "component_id": component_id,
                "asset_id": asset_id,
                "category": asset.get("category", "Componente externo"),
                "component_type_id": component_type,
                "manufacturer": asset.get("manufacturer"),
                "model": asset.get("model"),
                "product_code": asset.get("product_code"),
                "applicable_slots": list(asset.get("applicable_slots") or []),
                "image_url": visual.get("image_url"),
                "image_status": visual.get("image_status"),
                "image_caption": visual.get("image_caption"),
                "image_source_url": visual.get("image_source_url"),
                "technology": declared_ratings.get("chemistry"),
                "quantity": int(asset.get("quantity", 1) or 1),
                "description": asset.get("notes", ""),
                "attributes": [],
                "ports": [],
                "connectivity_profiles": [],
                "document_ids": [],
                "record_status": (
                    "APPROVED_REFERENCE_BASELINE"
                    if asset.get("engineering_approval_status") == "APPROVED_FOR_CONTROLLED_BENCH_TEST"
                    else "REGISTERED_UNVERIFIED"
                ),
                "selection_status": asset.get("selection_status", "SELECTED"),
                "engineering_approval_status": asset.get("engineering_approval_status"),
                "engineering_approval_scope": asset.get("engineering_approval_scope"),
                "engineering_approval_revision": asset.get("engineering_approval_revision"),
                "oem_verification_status": asset.get("oem_verification_status"),
                "procurement_status": asset.get("procurement_status"),
                "supplier_source_url": asset.get("supplier_source_url"),
                "manufacturer_source_url": asset.get("manufacturer_source_url"),
            }
            components[component_id] = component
            added += 1
        else:
            existing += 1
            # NG165:* records are baseline-owned reference objects. Update their
            # identity/approval metadata when the controlled MPN changes, while
            # retaining user measurements, user-declared values, ports and notes.
            previous_model = component.get("model")
            model_changed = bool(previous_model and previous_model != asset.get("model"))
            component.update({
                "component_id": component_id,
                "asset_id": asset_id,
                "category": asset.get("category", "Componente externo"),
                "component_type_id": component_type,
                "applicable_slots": list(asset.get("applicable_slots") or []),
                "manufacturer": asset.get("manufacturer"),
                "model": asset.get("model"),
                "product_code": asset.get("product_code"),
                "technology": declared_ratings.get("chemistry"),
                "description": asset.get("notes", ""),
                "selection_status": asset.get("selection_status", "SELECTED"),
                "oem_verification_status": asset.get("oem_verification_status"),
                "procurement_status": asset.get("procurement_status"),
                "supplier_source_url": asset.get("supplier_source_url"),
                "manufacturer_source_url": asset.get("manufacturer_source_url"),
                "engineering_approval_status": asset.get("engineering_approval_status"),
                "engineering_approval_scope": asset.get("engineering_approval_scope"),
                "engineering_approval_revision": asset.get("engineering_approval_revision"),
                "record_status": (
                    "APPROVED_REFERENCE_BASELINE"
                    if asset.get("engineering_approval_status") == "APPROVED_FOR_CONTROLLED_BENCH_TEST"
                    else component.get("record_status", "REGISTERED_UNVERIFIED")
                ),
                "baseline_reference_revision": baseline.get("engineering_approval_register", {}).get("revision"),
            })
            component.setdefault("quantity", int(asset.get("quantity", 1) or 1))
            if model_changed:
                raw_existing = component.get("attributes") or []
                if isinstance(raw_existing, list):
                    component["attributes"] = [
                        row for row in raw_existing
                        if not (
                            isinstance(row, dict)
                            and str(row.get("verification_status") or "").upper()
                            in {"VERIFIED_FROM_SOURCE", "VERIFIED_FROM_OEM", "UNVERIFIED_CANDIDATE", "UNKNOWN"}
                            and isinstance(row.get("provenance"), dict)
                            and (
                                row["provenance"].get("source_url")
                                or row["provenance"].get("url")
                                or row["provenance"].get("source")
                            )
                        )
                    ]
                component["connectivity_profiles"] = []
                if component.get("image_status") != "USER_UPLOADED":
                    component["image_url"] = visual.get("image_url")
                    component["image_status"] = visual.get("image_status")
                    component["image_caption"] = visual.get("image_caption")
                    component["image_source_url"] = visual.get("image_source_url")

        raw_attributes = component.get("attributes")
        if raw_attributes is None:
            raw_attributes = []
            component["attributes"] = raw_attributes

        def _upgrade_same_value(existing: dict[str, Any], incoming: dict[str, Any]) -> None:
            # Only upgrade evidence metadata when the numerical value and unit are
            # identical. User-declared values and edited values are never overwritten.
            old_status = str(existing.get("verification_status") or "UNKNOWN")
            new_status = str(incoming.get("verification_status") or "UNKNOWN")
            same_value = existing.get("value") == incoming.get("value")
            same_unit = str(existing.get("unit") or "").casefold() == str(incoming.get("unit") or "").casefold()
            if (
                same_value
                and same_unit
                and old_status in {"UNVERIFIED_CANDIDATE", "UNKNOWN"}
                and new_status in {"VERIFIED_FROM_SOURCE", "VERIFIED_FROM_OEM"}
            ):
                existing["verification_status"] = new_status
                existing["provenance"] = incoming.get("provenance") or existing.get("provenance") or {}

        def _add_reference_attribute(record: dict[str, Any]) -> None:
            name = str(record.get("name") or "")
            if not name:
                return
            if isinstance(raw_attributes, dict):
                current = raw_attributes.get(name)
                if current is None:
                    raw_attributes[name] = record
                elif isinstance(current, dict):
                    _upgrade_same_value(current, record)
                return
            if isinstance(raw_attributes, list):
                current = next(
                    (
                        item for item in raw_attributes
                        if isinstance(item, dict)
                        and str(item.get("attribute_id") or item.get("name") or item.get("id")) == name
                    ),
                    None,
                )
                if current is None:
                    raw_attributes.append(record)
                else:
                    _upgrade_same_value(current, record)

        for raw_name, raw_value in declared_ratings.items():
            mapped = _ATTRIBUTE_MAP.get(raw_name)
            if mapped is None:
                continue
            variable_id, unit = mapped
            _add_reference_attribute({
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

        profile_ids = {
            item.get("profile_id")
            for item in component.setdefault("connectivity_profiles", [])
            if isinstance(item, dict)
        }
        for profile in asset.get("connectivity_profiles", []):
            if isinstance(profile, dict) and profile.get("profile_id") not in profile_ids:
                component["connectivity_profiles"].append(dict(profile))
                profile_ids.add(profile["profile_id"])

        for reference in asset.get("reference_attributes", []):
            if not isinstance(reference, dict) or not reference.get("name"):
                continue
            provenance = reference.get("provenance") or {}
            _add_reference_attribute({
                "name": str(reference["name"]),
                "value": reference.get("value"),
                "unit": reference.get("unit"),
                "verification_status": reference.get(
                    "verification_status", "UNVERIFIED_CANDIDATE"
                ),
                "provenance": {
                    **provenance,
                    "source_location": (
                        provenance.get("source_location")
                        or "Manufacturer / product reference; exact hardware revision pending."
                    ),
                },
            })

        # Drop only known catalogue images that depict a different model/variant.
        # User-uploaded or otherwise user-selected photos are preserved.
        mismatched_reference_images = {
            "PV-MOD-001": {
                "https://bsg-i.nbxc.com/product/7d/ca/96/11ac0b7e0847f5fb76746a0c43.jpg%4095Q.webp",
            },
            "INV-001": {
                "https://www.exasoft.cz/epever-ipower-ip500-12-plus-t-menic-12v-230v-0-5kw-cista-sinus_ie16512987.jpg",
                "https://www.jabloshop.cz/image/cache/catalog/products/0/0316e679bc32b0cc60724ee73efa97c3-800x640.jpg",
            },
        }
        stale_model_photo = (
            asset_id in mismatched_reference_images
            and component.get("image_url") in mismatched_reference_images[asset_id]
            and component.get("image_status") != "USER_UPLOADED"
        )
        if stale_model_photo:
            component["image_url"] = None
            component["image_status"] = visual.get("image_status")
            component["image_caption"] = visual.get("image_caption")
            component["image_source_url"] = visual.get("image_source_url")
        elif not component.get("image_url"):
            for key in ("image_url", "image_status", "image_caption", "image_source_url"):
                if visual.get(key) is not None and not component.get(key):
                    component[key] = visual[key]

    # Preselect the complete approved power BOM; retain any explicit user replacement.
    reference_slots = {
        "PV-MOD-001": "pv_module",
        "PV-DISC-001": "pv_disconnect",
        "MPPT-001": "mppt_controller",
        "BESS-001": "battery_bank",
        "INV-001": "inverter_main",
        "MTR-AC-001": "ac_meter",
        "LOAD-AC-001": "electrical_load",
        "PV-CABLE-PAIR-001": "pv_cabling",
        "BATT-CABLE-001": "battery_dc_cabling",
        "BAT-FUSE-001": "battery_main_fuse",
        "BAT-MCB-001": "battery_main_breaker",
        "BAT-DISC-001": "battery_disconnect",
        "DC-BUSBAR-001": "dc_busbar",
        "AC-BOARD-001": "ac_distribution_board",
        "AC-CABLE-PAIR-001": "ac_cabling",
        "AC-MCB-001": "circuit_breaker",
        "PE-CABLE-001": "grounding_conductor",
        "TERM-RNB8-6S-001": "terminal_blocks",
    }
    quantity_by_slot = st.session_state.setdefault("inverse_component_quantities", {})
    bom_seed_version = int(st.session_state.get("inverse_reference_bom_version", 0) or 0)
    for asset_id, slot_id in reference_slots.items():
        component_id = f"NG165:{asset_id}"
        if component_id not in components:
            continue
        widget_key = f"inverse-anchor-{slot_id}"
        current_choice = st.session_state.get(widget_key)
        if current_choice not in components:
            st.session_state[widget_key] = component_id
        baseline_quantity = int(components[component_id].get("quantity", 1) or 1)
        if (
            bom_seed_version < 3
            and st.session_state.get(widget_key) == component_id
            and quantity_by_slot.get(slot_id) == 1
            and baseline_quantity > 1
        ):
            # Migrate only the old default quantity for a still-selected reference asset.
            # A different selected component or a non-default user quantity is preserved.
            quantity_by_slot[slot_id] = baseline_quantity
        else:
            quantity_by_slot.setdefault(slot_id, baseline_quantity)

    st.session_state["inverse_reference_bom_version"] = 3
    st.session_state["inverse_held_assets"] = baseline.get("held_assets", [])
    st.session_state["inverse_external_queue"] = baseline.get("external_device_selection_queue", [])
    legacy_pe = components.get("NG165:PE-CABLE-CAND-001")
    if legacy_pe is not None:
        legacy_pe["selection_status"] = "REJECTED"
        legacy_pe["record_status"] = "RETIRED_FROM_REFERENCE_BASELINE"
        legacy_pe["engineering_approval_status"] = "REJECTED"
        legacy_pe["engineering_approval_revision"] = "B"
        legacy_pe["description"] = (
            "Retirado de la línea base: RHONA H07V-K 1.5 mm² no cumple el mínimo OEM de 4 mm². "
            "La referencia vigente es LAPP H07V-K 1×4 mm² GNYE, artículo 4520003."
        )
    project = st.session_state.setdefault("ese_project", {})
    project.update({
        "name": "NG-DEMO-165",
        "country": project.get("country") or "Perú",
        "topology": project.get("topology") or "off_grid",
        "engineering_approval_register": baseline.get("engineering_approval_register", {}),
        "engineering_approval_status": baseline.get("baseline_status"),
        "engineering_approval_revision": baseline.get("engineering_approval_register", {}).get("revision"),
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
    """Collect only canonical variables participating in the equation graph.

    Per-instance electronics (each isolated RS-485 interface, DevKit, EMI filter,
    DC/DC and mounting accessory) retain their own attributes on the component
    records and must not collide as global system variables.
    """
    formula_catalog = get_equation_inventory()
    formula_variables = {
        name
        for formula in formula_catalog
        for name in [*formula.get("inputs", []), formula.get("output")]
        if name
    }
    values: dict[str, dict[str, Any]] = {}
    conflicts: list[dict[str, Any]] = []
    for slot_id, component_id in selected_ids.items():
        if not component_id or component_id not in components:
            continue
        component = components[component_id]
        for variable_id, record in _component_attribute_values(component).items():
            if variable_id not in formula_variables:
                continue
            if variable_id in values:
                current = values[variable_id]
                if str(current.get("value")) != str(record.get("value")) or str(current.get("unit")) != str(record.get("unit")):
                    conflicts.append({
                        "variable_id": variable_id,
                        "first_component": current.get("component"),
                        "first_value": current.get("value"),
                        "first_unit": current.get("unit"),
                        "second_component": record.get("component"),
                        "second_value": record.get("value"),
                        "second_unit": record.get("unit"),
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


def _reset_manual_value_on_variable_change() -> None:
    """Avoid carrying a numeric value from one physical dimension to another."""
    st.session_state["inverse_add_raw_value"] = ""


def _add_manual_value() -> None:
    variables = get_solar_variables()
    by_label = {f"{item.get('label', item['id'])} · {item['id']}": item for item in variables}

    # Keep the selector outside the form so its change triggers an immediate rerun.
    # The unit is rendered as text, not as a disabled widget whose stale value can persist.
    variable_label = st.selectbox(
        "Variable",
        list(by_label),
        key="inverse_add_variable",
        on_change=_reset_manual_value_on_variable_change,
    )
    definition = by_label[variable_label]
    unit = str(definition.get("unit") or "—")

    with st.form("inverse-design-add-parameter", clear_on_submit=True):
        st.markdown("**Agregar un dato técnico o un objetivo de diseño**")
        c1, c2 = st.columns([2, 1])
        raw_value = c1.text_input(
            f"Valor numérico ({unit})",
            key="inverse_add_raw_value",
            placeholder="No se aplican valores predeterminados",
        )
        with c2:
            st.caption("Unidad del catálogo")
            st.markdown(f"**{unit}**")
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

        variable_id = definition["id"]
        discrete_variables = {
            "series_module_count",
            "parallel_string_count",
            "battery_modules_series_count",
            "battery_strings_parallel_count",
            "inverter_units_series_count",
            "inverter_units_parallel_count",
            "inverter_total_unit_count",
            "mppt_controller_unit_count",
            "module_total_count",
            "battery_module_total_count",
        }
        if variable_id in discrete_variables:
            if value < 1 or not value.is_integer():
                st.error("Esta variable representa una cantidad física discreta: ingresa un entero igual o mayor que 1.")
                return
            value = int(value)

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
        st.session_state.pop("inverse_design_result", None)
        st.session_state.pop("inverse_supplier_results", None)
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
            "digikey_client_id": str(st.secrets.get("DIGIKEY_CLIENT_ID", "") or ""),
            "digikey_client_secret": str(st.secrets.get("DIGIKEY_CLIENT_SECRET", "") or ""),
        }
    except Exception:
        secret_values = {}
    return SupplierCredentials(
        mouser_api_key=secret_values.get("mouser_api_key") or os.getenv("MOUSER_API_KEY"),
        nexar_client_id=secret_values.get("nexar_client_id") or os.getenv("NEXAR_CLIENT_ID"),
        nexar_client_secret=secret_values.get("nexar_client_secret") or os.getenv("NEXAR_CLIENT_SECRET"),
        digikey_client_id=secret_values.get("digikey_client_id") or os.getenv("DIGIKEY_CLIENT_ID"),
        digikey_client_secret=secret_values.get("digikey_client_secret") or os.getenv("DIGIKEY_CLIENT_SECRET"),
    )


@st.cache_data(ttl=24 * 60 * 60, show_spinner=False)
def _load_public_component_library_cached(library_id: str) -> pd.DataFrame:
    """Cache the public NREL/SAM CSVs for one day; no credentials or API keys."""
    return load_public_component_library(library_id)


def _render_public_catalog_search(slot_id: str, library_id: str) -> None:
    """Search and import a record from an open CEC/SAM performance library."""
    source = PUBLIC_COMPONENT_LIBRARIES[library_id]
    results_key = f"inverse-public-results-{slot_id}"
    error_key = f"inverse-public-error-{slot_id}"
    query_key = f"inverse-public-query-{slot_id}"
    selected_key = f"inverse-public-selected-{slot_id}"

    with st.expander("Biblioteca pública global · NREL / CEC", expanded=False):
        st.caption(
            f"{source['label']} · {source['record_count_snapshot']:,} registros "
            f"en la instantánea {source['snapshot_version']} · sin API key."
        )
        st.caption(source["scope"])
        st.markdown(f"[Fuente CSV original]({source['source_url']})")
        query = st.text_input(
            "Fabricante, modelo, serie o código",
            placeholder="Ej. Trina 450, Canadian Solar, ABB PVI",
            key=query_key,
        )
        if st.button(
            "Buscar en biblioteca pública",
            key=f"inverse-public-search-{slot_id}",
            width="stretch",
        ):
            if len(query.strip()) < 2:
                st.session_state[error_key] = "Introduce al menos dos caracteres."
                st.session_state[results_key] = []
            else:
                try:
                    with st.spinner("Consultando la biblioteca pública de modelos…"):
                        frame = _load_public_component_library_cached(library_id)
                        matches = search_public_component_frame(
                            library_id, frame, query, limit=50
                        )
                    st.session_state[results_key] = matches
                    st.session_state[f"inverse-public-total-{slot_id}"] = len(frame)
                    st.session_state[error_key] = None
                    st.session_state.pop(selected_key, None)
                except Exception as exc:
                    st.session_state[results_key] = []
                    st.session_state[error_key] = (
                        f"No se pudo consultar la biblioteca pública: {type(exc).__name__}: {exc}"
                    )

        error = st.session_state.get(error_key)
        if error:
            st.warning(error)

        matches = st.session_state.get(results_key, [])
        if not matches:
            st.caption("Escribe un fabricante o modelo y ejecuta la búsqueda.")
            return

        total_records = st.session_state.get(f"inverse-public-total-{slot_id}")
        st.success(
            f"{len(matches)} coincidencias mostradas"
            + (f" · {total_records:,} registros totales en la fuente." if total_records else ".")
        )
        selected_index = st.selectbox(
            "Modelo encontrado",
            options=list(range(len(matches))),
            format_func=lambda index: (
                f"{matches[index].get('manufacturer') or 'Fabricante no identificado'}"
                f" · {matches[index].get('model')}"
            ),
            key=selected_key,
        )
        candidate = matches[selected_index]
        st.markdown(f"**{candidate.get('model')}**")
        st.caption(
            f"{candidate.get('manufacturer') or 'Fabricante no identificado'}"
            f" · {candidate.get('application_scope')}"
        )
        preview_rows = [
            {
                "Parámetro": item["name"],
                "Valor": item["value"],
                "Unidad": item.get("unit") or "—",
                "Estado": "Candidato · biblioteca pública",
            }
            for item in candidate.get("attributes", [])[:12]
        ]
        if preview_rows:
            st.dataframe(preview_rows, width="stretch", hide_index=True)
        st.warning(
            "Este es un registro de rendimiento/modelo público, no una aprobación OEM. "
            "Confirma el MPN comercial, la revisión de la ficha y los límites que no aparezcan "
            "en esta biblioteca antes de utilizarlo en un diseño."
        )
        if st.button(
            "Añadir al inventario local y seleccionar este modelo",
            key=f"inverse-public-add-{slot_id}",
            type="primary",
            width="stretch",
        ):
            components = st.session_state.setdefault("ese_components", {})
            component_id = candidate["component_id"]
            if component_id not in components:
                components[component_id] = candidate
            st.session_state["inverse_supplier_pending_slot_assignment"] = {
                "slot_id": slot_id,
                "component_id": component_id,
            }
            st.success("Registro añadido al inventario local como candidato sin verificar.")
            st.rerun()


def _auto_supplier_constraints(
    family_label: str,
    result: dict[str, Any] | None,
) -> dict[str, dict[str, Any]]:
    result = result or {}
    definitions = {item["id"]: item for item in get_attributes()}
    values = result.get("values", {})
    constraints: dict[str, dict[str, Any]] = {}

    for attribute_id, variable_id, operator in FAMILY_CANDIDATE_RULES.get(family_label, []):
        raw = values.get(variable_id)
        if not isinstance(raw, dict) or raw.get("value") is None:
            continue
        definition = definitions.get(attribute_id)
        if definition is None:
            continue
        constraints[attribute_id] = {
            "value": raw["value"],
            "unit": definition.get("unit"),
            "operator": operator,
            "source": "INVERSE_EQUATION",
            "source_variable": variable_id,
        }

    if family_label == "Convertidor DC/DC 12.8 V a 5 V":
        constraints["dc_output_voltage_v"] = {
            "value": 5.0,
            "unit": definitions.get("dc_output_voltage_v", {}).get("unit", "V"),
            "operator": "==",
            "source": "PROJECT_ARCHITECTURE_REQUIREMENT",
            "source_variable": None,
        }

    if family_label in {"Módulo fotovoltaico", "Batería LiFePO4"}:
        if family_label == "Módulo fotovoltaico":
            energy_or_power_key = "pv_dc_power_estimate_w"
            design_counts = ("series_module_count", "parallel_string_count")
            candidate_attribute = "maximum_power_w"
            candidate_unit = "W"
        else:
            energy_or_power_key = "battery_bank_nominal_energy_kwh"
            design_counts = (
                "battery_modules_series_count",
                "battery_strings_parallel_count",
            )
            candidate_attribute = "nominal_energy_kwh"
            candidate_unit = "kWh"

        required_total = values.get(energy_or_power_key, {}).get("value")
        counts = [values.get(key, {}).get("value") for key in design_counts]
        try:
            module_count = float(counts[0]) * float(counts[1])
            required_per_module = float(required_total) / module_count
        except (TypeError, ValueError, ZeroDivisionError):
            required_per_module = None
        if required_per_module is not None and math_is_finite(required_per_module):
            constraints[candidate_attribute] = {
                "value": required_per_module,
                "unit": candidate_unit,
                "operator": ">=",
                "source": "INVERSE_EQUATION_PER_MODULE",
                "source_variable": energy_or_power_key,
                "design_count_variables": list(design_counts),
            }

        if family_label == "Batería LiFePO4":
            parallel_count = values.get("battery_strings_parallel_count", {}).get("value")
            current_requirements = (
                ("discharge_current_max_a", "inverter_dc_current_continuous_a"),
                ("charge_current_max_a", "mppt_battery_charge_current_a"),
            )
            try:
                parallel_count = float(parallel_count)
                if parallel_count <= 0 or not parallel_count.is_integer():
                    raise ValueError("parallel count must be a positive integer")
            except (TypeError, ValueError):
                parallel_count = None
            if parallel_count is not None:
                for candidate_attribute, system_variable in current_requirements:
                    total_current = values.get(system_variable, {}).get("value")
                    try:
                        per_pack_current = float(total_current) / parallel_count
                    except (TypeError, ValueError, ZeroDivisionError):
                        continue
                    if math_is_finite(per_pack_current):
                        constraints[candidate_attribute] = {
                            "value": per_pack_current,
                            "unit": definitions.get(candidate_attribute, {}).get("unit"),
                            "operator": ">=",
                            "source": "INVERSE_EQUATION_PER_PARALLEL_BATTERY_STRING",
                            "source_variable": system_variable,
                            "parallel_string_count": int(parallel_count),
                        }

    return constraints

def _add_supplier_constraint() -> None:
    definitions = get_attributes()
    by_label = {
        f"{item.get('label', item['id'])} · {item['id']} [{item.get('unit') or '—'}]": item
        for item in definitions
    }
    with st.form("inverse-supplier-manual-constraint", clear_on_submit=True):
        st.markdown("**Añadir una restricción paramétrica**")
        selected_label = st.selectbox("Atributo del catálogo", list(by_label))
        definition = by_label[selected_label]
        categorical = definition.get("value_type") not in {"number", "integer"}
        operators = ["=="] if categorical else [">=", "<=", "==", ">", "<"]
        c1, c2 = st.columns([1, 2])
        operator = c1.selectbox("Operador", operators)
        raw_value = c2.text_input(
            "Valor requerido",
            placeholder="Ej. 60; 2.5; LiFePO4; Modbus RTU",
        )
        submitted = st.form_submit_button("Añadir restricción")
    if not submitted:
        return
    token = raw_value.strip().replace(",", ".")
    if not token:
        st.error("La restricción requiere un valor.")
        return
    if categorical:
        value: float | str = raw_value.strip()
    else:
        try:
            value = float(token)
        except ValueError:
            st.error("El atributo requiere un valor numérico en la unidad del catálogo.")
            return
        if not math_is_finite(value):
            st.error("El valor debe ser finito.")
            return
    current = dict(st.session_state.get("inverse_supplier_manual_constraints", {}))
    current[definition["id"]] = {
        "value": value,
        "unit": definition.get("unit"),
        "operator": operator,
        "source": "USER_DEFINED_FILTER",
    }
    st.session_state["inverse_supplier_manual_constraints"] = current
    st.success(f"Restricción añadida: {definition['id']} {operator} {value} {definition.get('unit') or ''}.")


def _render_supplier_search(result: dict[str, Any] | None) -> None:
    st.subheader("5. Búsqueda comercial universal y abastecimiento regional")
    st.caption(
        "Consulta en línea los catálogos habilitados y contrasta sus atributos contra las "
        "restricciones derivadas de la configuración eléctrica."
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
        width="stretch",
        hide_index=True,
    )

    family_options = sorted(FAMILY_CANDIDATE_RULES)
    current_family = st.session_state.get("inverse_supplier_family", "Módulo fotovoltaico")
    if current_family not in family_options:
        current_family = "Módulo fotovoltaico"
    family_label = st.selectbox(
        "Familia / función del componente",
        family_options,
        index=family_options.index(current_family),
        key="inverse_supplier_family",
    )

    country_options = {
        "Perú": ("PE", "PEN"),
        "Estados Unidos": ("US", "USD"),
        "México": ("MX", "MXN"),
        "Brasil": ("BR", "BRL"),
        "Chile": ("CL", "CLP"),
        "Colombia": ("CO", "COP"),
        "Reino Unido": ("GB", "GBP"),
        "Alemania": ("DE", "EUR"),
        "España": ("ES", "EUR"),
        "Otro país (código ISO)": ("", "USD"),
    }
    country_names = list(country_options)
    current_country = st.session_state.get("inverse_destination_country_name", "Perú")
    if current_country not in country_options:
        current_country = "Perú"
    region_col, currency_col, policy_col = st.columns([1.5, 1, 1.8])
    country_name = region_col.selectbox(
        "País de mercado / destino",
        country_names,
        index=country_names.index(current_country),
        key="inverse_destination_country_name",
    )
    country_code, suggested_currency = country_options[country_name]
    if not country_code:
        custom_country_col, custom_code_col = st.columns([2, 1])
        country_name = custom_country_col.text_input(
            "Nombre del país de destino",
            value=st.session_state.get("inverse_custom_country_name", ""),
            key="inverse_custom_country_name",
        ).strip() or "Destino personalizado"
        country_code = custom_code_col.text_input(
            "Código ISO 3166-1 alfa-2",
            value=st.session_state.get("inverse_custom_country_code", ""),
            max_chars=2,
            key="inverse_custom_country_code",
            help="Dos letras, por ejemplo PE, AR, EC, BO o CA.",
        ).strip().upper()
        if len(country_code) != 2 or not country_code.isalpha():
            st.warning("Introduce un código de país ISO de dos letras para consultar proveedores.")
            country_code = "US"
        suggested_currency = "USD"
    currency_options = ["PEN", "USD", "EUR", "MXN", "BRL", "CLP", "COP", "GBP", "Otra (ISO-4217)"]
    current_currency = st.session_state.get("inverse_destination_currency", suggested_currency)
    if current_currency not in currency_options:
        current_currency = suggested_currency
    currency = currency_col.selectbox(
        "Moneda",
        currency_options,
        index=currency_options.index(current_currency) if current_currency in currency_options else 1,
        key="inverse_destination_currency",
    )
    if currency == "Otra (ISO-4217)":
        currency = currency_col.text_input(
            "Código ISO 4217",
            value=st.session_state.get("inverse_custom_currency", "USD"),
            max_chars=3,
            key="inverse_custom_currency",
        ).strip().upper()
        if len(currency) != 3 or not currency.isalpha():
            st.warning("La moneda debe ser un código ISO 4217 de tres letras.")
            currency = "USD"
    delivery_policy = policy_col.selectbox(
        "Política de abastecimiento",
        ["Permitir candidatos sin entrega confirmada", "Solo entrega confirmada al país"],
        key="inverse_delivery_policy",
    )
    strict_delivery = delivery_policy.startswith("Solo")
    st.caption(
        f"Mercado consultado: {country_name} ({country_code}) · {currency}. "
        "Nexar puede contextualizar inventario por país, pero no garantiza el envío a ese destino. "
        "Mouser Search no proporciona por sí solo confirmación de entrega regional."
    )

    automatic_constraints = _auto_supplier_constraints(family_label, result)
    manual_constraints = dict(st.session_state.get("inverse_supplier_manual_constraints", {}))
    constraints = dict(automatic_constraints)
    overridden = sorted(set(constraints).intersection(manual_constraints))
    constraints.update(manual_constraints)
    if automatic_constraints:
        st.markdown("**Requisitos derivados de las ecuaciones**")
        st.dataframe(
            pd.DataFrame([
                {
                    "Atributo": attribute_id,
                    "Condición": f"{rule['operator']} {rule['value']} {rule.get('unit') or ''}",
                    "Origen": rule.get("source_variable") or rule.get("source"),
                }
                for attribute_id, rule in automatic_constraints.items()
            ]),
            width="stretch",
            hide_index=True,
        )
    else:
        st.info(
            "No hay requisitos automáticos suficientes para esta familia. "
            "La búsqueda por MPN seguirá disponible, pero la compatibilidad quedará en HOLD."
        )
    if overridden:
        st.warning("Los filtros manuales sustituyen los automáticos para: " + ", ".join(overridden))

    required_variables = FAMILY_REQUIRED_VARIABLES.get(family_label, [])
    current_values = (result or {}).get("values", {})
    missing_required = [
        variable_id for variable_id in required_variables
        if not isinstance(current_values.get(variable_id), dict)
        or current_values[variable_id].get("value") is None
    ]
    if missing_required:
        labels = _variable_labels()
        st.warning(
            "La búsqueda todavía no puede aplicar todos los filtros de ingeniería. "
            "Faltan parámetros de diseño/OEM: "
            + "; ".join(labels.get(item, item) for item in missing_required)
            + ". Completa los datos conocidos o incorpora primero un equipo ancla; "
            "los candidatos seguirán en HOLD cuando la compatibilidad no pueda demostrarse."
        )

    with st.expander("Definir o refinar filtros paramétricos", expanded=False):
        _add_supplier_constraint()
        current_filters = st.session_state.get("inverse_supplier_manual_constraints", {})
        if current_filters:
            definitions = {item["id"]: item for item in get_attributes()}
            st.dataframe(pd.DataFrame([
                {
                    "Atributo": definitions.get(key, {}).get("label", key),
                    "ID": key,
                    "Operador": rule.get("operator"),
                    "Límite": rule.get("value", rule.get("values", rule.get("lower"))),
                    "Unidad": rule.get("unit") or "—",
                }
                for key, rule in current_filters.items()
            ]), width="stretch", hide_index=True)
            remove_id = st.selectbox(
                "Filtro manual que se retirará",
                list(current_filters),
                key="inverse-supplier-remove-filter-id",
            )
            if st.button("Retirar filtro manual", key="inverse-supplier-remove-filter"):
                remaining = dict(current_filters)
                remaining.pop(remove_id, None)
                st.session_state["inverse_supplier_manual_constraints"] = remaining
                st.rerun()

    requirement_values = {
        attribute_id: {
            "value": rule.get("value"),
            "unit": rule.get("unit"),
            "operator": rule.get("operator"),
        }
        for attribute_id, rule in constraints.items()
    }
    exact_mpn = st.text_input(
        "MPN exacto / código de fabricante (opcional)",
        placeholder="Ej. ISO1410DWR, XTRA2210N-XDS2",
        key="inverse_supplier_mpn",
    )
    search_col, limit_col = st.columns([3, 1])
    custom_query = search_col.text_input(
        "Descripción / características adicionales",
        placeholder="Ej. aislamiento galvánico, 3.3 V UART, half-duplex",
        key="inverse_supplier_query",
    )
    limit = limit_col.number_input(
        "Resultados/proveedor",
        min_value=1,
        max_value=50,
        value=20,
        step=1,
        key="inverse_supplier_limit",
    )
    generated_query = build_parametric_search_query(family_label, requirement_values, custom_query)
    search_query = f"MPN EXACTO: {exact_mpn.strip()}" if exact_mpn.strip() else generated_query
    st.caption(f"Consulta generada: {search_query}")

    configured_sources = [
        item["provider"] for item in statuses
        if item["configured"] and item["provider"] in {"Mouser", "Nexar / Octopart", "DigiKey"}
    ]
    selected_sources = st.multiselect(
        "Catálogos a consultar",
        ["Mouser", "Nexar / Octopart", "DigiKey"],
        default=configured_sources,
        key="inverse_supplier_sources",
    )

    refresh_col, interval_col = st.columns([1.6, 1])
    auto_refresh = refresh_col.toggle(
        "Actualizar automáticamente",
        value=st.session_state.get("inverse_supplier_auto_refresh", False),
        key="inverse_supplier_auto_refresh",
        help="Vuelve a consultar las API mientras la sesión está activa. Se aplican las cuotas y límites de cada proveedor.",
    )
    refresh_interval = interval_col.selectbox(
        "Intervalo",
        [300, 900, 1800, 3600],
        index=0,
        format_func=lambda value: {300: "5 min", 900: "15 min", 1800: "30 min", 3600: "60 min"}[value],
        key="inverse_supplier_refresh_interval",
    )

    with st.expander("Registrar oferta OEM / distribuidor no indexada", expanded=False):
        with st.form("inverse-manual-supplier-candidate", clear_on_submit=True):
            manufacturer = st.text_input("Fabricante", key="inverse-manual-manufacturer")
            mpn = st.text_input("Modelo / MPN", key="inverse-manual-mpn")
            seller = st.text_input("Distribuidor / vendedor", key="inverse-manual-seller")
            description = st.text_input("Descripción", key="inverse-manual-description")
            datasheet_url = st.text_input("URL de ficha técnica OEM", key="inverse-manual-datasheet")
            product_url = st.text_input("URL de producto / cotización", key="inverse-manual-product-url")
            image_url = st.text_input("URL de imagen (opcional)", key="inverse-manual-image-url")
            availability = st.text_input("Stock / disponibilidad declarada", key="inverse-manual-stock")
            c1, c2 = st.columns(2)
            raw_price = c1.text_input("Precio unitario", key="inverse-manual-price")
            manual_currency = c2.selectbox(
                "Moneda",
                ["PEN", "USD", "EUR", "MXN", "BRL", "CLP", "COP", "GBP"],
                index=0 if currency == "PEN" else 1,
                key="inverse-manual-currency",
            )
            c3, c4 = st.columns(2)
            shipping_raw = c3.text_input("Flete", key="inverse-manual-shipping")
            tax_raw = c4.text_input("Impuestos / gestión", key="inverse-manual-taxes")
            quote_reference = st.text_input("N.º de cotización", key="inverse-manual-quote-reference")
            delivery_confirmed = st.checkbox(
                f"El vendedor confirmó la entrega en {country_name}",
                value=False,
                key="inverse-manual-delivery-confirmed",
            )
            delivery_evidence = st.text_input("Evidencia de entrega / condición comercial", key="inverse-manual-delivery-evidence")
            submitted_manual_candidate = st.form_submit_button("Registrar oferta")

        if submitted_manual_candidate:
            if not manufacturer.strip() and not mpn.strip():
                st.error("Indica al menos fabricante o MPN.")
            else:
                try:
                    def parse_optional_money(raw: str, label: str) -> float | None:
                        if not raw.strip():
                            return None
                        value = float(raw.strip().replace(",", "."))
                        if not math_is_finite(value) or value < 0:
                            raise ValueError(f"{label} debe ser finito y no negativo.")
                        return value
                    unit_price = parse_optional_money(raw_price, "Precio")
                    shipping_cost = parse_optional_money(shipping_raw, "Flete")
                    tax_cost = parse_optional_money(tax_raw, "Impuestos")
                    if delivery_confirmed and (not quote_reference.strip() or not delivery_evidence.strip()):
                        raise ValueError("La entrega confirmada requiere número de cotización y evidencia.")
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    manual_candidate = {
                        "provider": "OEM / Distribuidor (manual)",
                        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                        "manufacturer": manufacturer.strip() or None,
                        "mpn": mpn.strip() or None,
                        "distributor_part_number": None,
                        "description": description.strip() or None,
                        "category": family_label,
                        "datasheet_url": datasheet_url.strip() or None,
                        "product_url": product_url.strip() or None,
                        "image_url": image_url.strip() or None,
                        "availability": availability.strip() or "Por cotizar",
                        "stock_quantity": None,
                        "lifecycle": None,
                        "lead_time_days": None,
                        "minimum_order_quantity": None,
                        "order_multiple": None,
                        "price_breaks": (
                            [{"quantity": 1, "price": unit_price, "currency": manual_currency}]
                            if unit_price is not None else []
                        ),
                        "unit_price": unit_price,
                        "currency": manual_currency if unit_price is not None else None,
                        "shipping_cost": shipping_cost,
                        "tax_cost": tax_cost,
                        "seller": seller.strip() or None,
                        "quote_reference": quote_reference.strip() or None,
                        "manual_quote": True,
                        "delivery_country": country_code,
                        "market_context_country": country_code,
                        "market_context_currency": manual_currency,
                        "delivery_confirmed": bool(delivery_confirmed),
                        "delivery_status": "DELIVERY_CONFIRMED" if delivery_confirmed else "DELIVERY_HOLD",
                        "delivery_evidence": delivery_evidence.strip() or None,
                        "attributes": {},
                        "canonical_attributes": {},
                        "unmapped_attributes": [],
                        "search_query": search_query,
                        "raw_provider": {},
                    }
                    st.session_state.setdefault("inverse_supplier_results", []).append(manual_candidate)
                    st.session_state["inverse_supplier_query_used"] = search_query
                    st.session_state["inverse_supplier_family_used"] = family_label
                    st.session_state["inverse_supplier_constraints_used"] = constraints
                    st.session_state["inverse_supplier_destination_context"] = {
                        "country": country_code,
                        "currency": currency,
                        "strict_delivery": strict_delivery,
                    }
                    st.success("Oferta agregada como candidato no verificado.")
                    st.rerun()

    manual_trigger = bool(st.session_state.pop("inverse_supplier_trigger_search", False))
    search_clicked = st.button(
        "Buscar alternativas comerciales",
        type="primary",
        key="inverse_supplier_search",
        width="stretch",
    )
    if search_clicked or manual_trigger:
        search_config = {
            "query": generated_query,
            "exact_mpn": exact_mpn,
            "sources": selected_sources,
            "credentials": credentials,
            "limit": int(limit),
            "country": country_code,
            "currency": currency,
            "refresh_details": True,
        }
        found, errors = _fetch_supplier_candidates(**search_config)
        manual_results = [
            item for item in st.session_state.get("inverse_supplier_results", [])
            if item.get("manual_quote")
        ]
        st.session_state["inverse_supplier_search_config"] = search_config
        st.session_state["inverse_supplier_results"] = found + manual_results
        st.session_state["inverse_supplier_errors"] = errors
        st.session_state["inverse_supplier_query_used"] = search_query
        st.session_state["inverse_supplier_family_used"] = family_label
        st.session_state["inverse_supplier_constraints_used"] = constraints
        st.session_state["inverse_supplier_destination_context"] = {
            "country": country_code,
            "currency": currency,
            "strict_delivery": strict_delivery,
        }
        st.session_state["inverse_supplier_last_refresh_utc"] = datetime.now(timezone.utc).isoformat()

    def render_candidate_cards() -> None:
        candidates = st.session_state.get("inverse_supplier_results", [])
        for message in st.session_state.get("inverse_supplier_errors", []):
            st.warning(message)
        if not candidates:
            st.info("No hay resultados. Ejecuta una búsqueda cuando existan credenciales configuradas.")
            return

        used_query = st.session_state.get("inverse_supplier_query_used")
        used_context = st.session_state.get("inverse_supplier_destination_context", {})
        if used_query and used_query != search_query:
            st.warning("Los resultados corresponden a una consulta anterior. Ejecuta una búsqueda nueva.")
        if used_context and used_context.get("country") != country_code:
            st.warning("Los resultados corresponden a otro país de mercado. Ejecuta una búsqueda nueva.")

        evaluations = [
            evaluate_candidate_constraints(item, st.session_state.get("inverse_supplier_constraints_used", constraints))
            for item in candidates
        ]
        visible_indices = [
            index for index, item in enumerate(candidates)
            if not strict_delivery or item.get("delivery_confirmed") is True
        ]
        st.caption(f"{len(visible_indices)} de {len(candidates)} resultados visibles")
        if strict_delivery and not visible_indices:
            st.warning(
                "La política exige entrega confirmada. El país de mercado de Nexar y el catálogo de Mouser "
                "no confirman por sí solos el envío al destino; registra una cotización verificable."
            )

        for index in visible_indices:
            item = candidates[index]
            evaluation = evaluations[index]
            mapped = item.get("canonical_attributes") or {}
            mapped_count = sum(
                1 for record in mapped.values()
                if isinstance(record, dict) and record.get("value") is not None
            )
            price_breaks = item.get("price_breaks") or []
            price_text = " · ".join(
                f"{price.get('quantity') or '1'}+: {price.get('price')} {price.get('currency') or ''}".strip()
                for price in price_breaks[:3]
            ) or (
                f"{item.get('unit_price')} {item.get('currency') or ''}".strip()
                if item.get("unit_price") is not None else "Precio no publicado"
            )
            stock_text = item.get("stock_quantity")
            if stock_text is None:
                stock_text = item.get("availability") or "Stock no informado"
            delivery_text = "CONFIRMADA" if item.get("delivery_confirmed") is True else "NO CONFIRMADA"
            market_country = item.get("market_context_country") or "Sin filtro regional"
            labels = [
                ("COMPATIBILIDAD", evaluation.get("status") or "HOLD"),
                ("ENTREGA", delivery_text),
                ("MERCADO", market_country),
                ("MONEDA API", item.get("market_context_currency") or item.get("currency") or "No informada"),
                ("FUENTE", item.get("provider") or "—"),
                ("FABRICANTE", item.get("manufacturer") or "—"),
                ("MPN", item.get("mpn") or "Sin MPN"),
                ("DISTRIBUIDOR", item.get("seller") or "—"),
                ("SKU DISTRIBUIDOR", item.get("distributor_part_number") or "—"),
                ("STOCK", stock_text),
                ("PRECIO", price_text),
                ("FLETE", item.get("shipping_cost") if item.get("shipping_cost") is not None else "No cotizado"),
                ("IMPUESTOS", item.get("tax_cost") if item.get("tax_cost") is not None else "No cotizados"),
                ("PLAZO", item.get("lead_time_days") or item.get("lead_time") or "No informado"),
                ("ACTUALIZADO UTC", item.get("retrieved_at_utc") or "No informado"),
                ("ATRIBUTOS MAPEADOS", f"{mapped_count}/{len(mapped)}"),
                ("FRESCURA COMERCIAL", item.get("commercial_data_freshness") or "Según proveedor"),
            ]
            with st.container(border=True):
                image_col, details_col = st.columns([0.8, 5.2], vertical_alignment="center")
                image_url = item.get("image_url")
                if isinstance(image_url, str) and image_url.startswith(("https://", "http://")):
                    try:
                        image_col.image(image_url, width=88)
                    except Exception:
                        image_col.caption("Sin imagen")
                else:
                    image_col.caption("Sin imagen")
                details_col.markdown(
                    f"**{html.escape(str(item.get('manufacturer') or 'Fabricante desconocido'))}**"
                    f" · {html.escape(str(item.get('mpn') or 'MPN no informado'))}"
                )
                if item.get("description"):
                    details_col.caption(str(item.get("description")))
                chips = " ".join(
                    f"<span style='display:inline-block;border:1px solid rgba(128,128,128,.35);"
                    f"border-radius:4px;padding:2px 6px;margin:2px 3px 2px 0;font-size:11px;'>"
                    f"<b>{html.escape(str(label))}</b> {html.escape(str(value))}</span>"
                    for label, value in labels
                )
                details_col.markdown(chips, unsafe_allow_html=True)
                tech_labels = []
                for attribute_id, record in mapped.items():
                    if not isinstance(record, dict) or record.get("value") is None:
                        continue
                    definition = next(
                        (attribute for attribute in get_attributes() if attribute.get("id") == attribute_id),
                        {},
                    )
                    tech_labels.append(
                        f"<span style='display:inline-block;border:1px solid rgba(128,128,128,.25);"
                        f"border-radius:3px;padding:1px 5px;margin:2px 3px 2px 0;font-size:10px;'>"
                        f"{html.escape(str(definition.get('label') or attribute_id))}: "
                        f"<b>{html.escape(str(record.get('value')))} "
                        f"{html.escape(str(record.get('unit') or definition.get('unit') or ''))}</b></span>"
                    )
                for raw_attribute in item.get("unmapped_attributes") or []:
                    if isinstance(raw_attribute, dict) and raw_attribute.get("raw_label") is not None:
                        tech_labels.append(
                            f"<span style='display:inline-block;border:1px dashed rgba(128,128,128,.45);"
                            f"border-radius:3px;padding:1px 5px;margin:2px 3px 2px 0;font-size:10px;'>"
                            f"{html.escape(str(raw_attribute.get('raw_label')))}: "
                            f"<b>{html.escape(str(raw_attribute.get('raw_value') or 'Sin valor'))}</b> · sin mapear</span>"
                        )
                if tech_labels:
                    details_col.markdown(" ".join(tech_labels), unsafe_allow_html=True)
                if item.get("datasheet_url"):
                    details_col.markdown(f"[Datasheet OEM]({item['datasheet_url']})")
                if item.get("product_url"):
                    details_col.markdown(f"[Producto / oferta]({item['product_url']})")
                with details_col.expander("Todos los datos técnicos y comerciales · campos originales del proveedor"):
                    full_fields = _flatten_product_fields({
                        "registro_normalizado": {
                            key: value for key, value in item.items()
                            if key != "raw_provider"
                        },
                        "respuesta_original": item.get("raw_provider") or {},
                    })
                    full_chips = " ".join(
                        f"<span style='display:inline-block;border:1px solid rgba(128,128,128,.25);"
                        f"border-radius:3px;padding:2px 5px;margin:2px 3px 2px 0;font-size:10px;'>"
                        f"<b>{html.escape(field)}</b>: {html.escape(value)}</span>"
                        for field, value in full_fields
                    )
                    details_col.markdown(full_chips, unsafe_allow_html=True)

        if visible_indices:
            selected_index = st.selectbox(
                "Candidato para incorporar",
                visible_indices,
                format_func=lambda index: (
                    f"{candidates[index].get('manufacturer') or 'Fabricante desconocido'} · "
                    f"{candidates[index].get('mpn') or 'MPN no informado'} · "
                    f"{candidates[index].get('provider')}"
                ),
                key="inverse_supplier_candidate",
            )
            selected_candidate = candidates[selected_index]
            selected_evaluation = evaluations[selected_index]
            if selected_evaluation.get("checks"):
                st.dataframe(pd.DataFrame(selected_evaluation["checks"]), width="stretch", hide_index=True)
            if selected_candidate.get("unmapped_attributes"):
                with st.expander("Atributos de proveedor sin mapear"):
                    st.dataframe(pd.DataFrame(selected_candidate["unmapped_attributes"]), width="stretch", hide_index=True)

            if st.button("Incorporar como candidato no verificado", key="inverse_supplier_add_candidate"):
                manufacturer_key = (selected_candidate.get("manufacturer") or "").strip().casefold()
                mpn_key = (selected_candidate.get("mpn") or "").strip().casefold()
                identity_key = f"{manufacturer_key}|{mpn_key}" if mpn_key else "|".join([
                    str(selected_candidate.get("provider") or ""),
                    manufacturer_key,
                    str(selected_candidate.get("description") or "").strip().casefold(),
                ])
                component_id = "SUP:" + hashlib.sha256(identity_key.encode("utf-8")).hexdigest()[:16]
                offer_record = {
                    "provider": selected_candidate.get("provider"),
                    "seller": selected_candidate.get("seller"),
                    "distributor_part_number": selected_candidate.get("distributor_part_number"),
                    "availability": selected_candidate.get("availability"),
                    "stock_quantity": selected_candidate.get("stock_quantity"),
                    "price_breaks": selected_candidate.get("price_breaks") or [],
                    "lead_time": selected_candidate.get("lead_time_days") or selected_candidate.get("lead_time"),
                    "product_url": selected_candidate.get("product_url"),
                    "unit_price": selected_candidate.get("unit_price"),
                    "currency": selected_candidate.get("currency"),
                    "shipping_cost": selected_candidate.get("shipping_cost"),
                    "tax_cost": selected_candidate.get("tax_cost"),
                    "quote_reference": selected_candidate.get("quote_reference"),
                    "retrieved_at_utc": selected_candidate.get("retrieved_at_utc"),
                    "delivery_country": selected_candidate.get("delivery_country") or country_code,
                    "delivery_confirmed": selected_candidate.get("delivery_confirmed") is True,
                    "delivery_status": selected_candidate.get("delivery_status") or "DELIVERY_HOLD",
                    "delivery_evidence": selected_candidate.get("delivery_evidence"),
                    "candidate_evaluation": selected_evaluation,
                }
                candidate_attributes = [
                    {
                        "name": variable_id,
                        "value": record["value"],
                        "unit": record.get("unit"),
                        "verification_status": "SUPPLIER_CATALOG_CANDIDATE",
                        "provenance": {
                            "provider": selected_candidate.get("provider"),
                            "mpn": selected_candidate.get("mpn"),
                            "raw_label": record.get("raw_label"),
                            "raw_value": record.get("raw_value"),
                            "search_query": st.session_state.get("inverse_supplier_query_used"),
                        },
                    }
                    for variable_id, record in (selected_candidate.get("canonical_attributes") or {}).items()
                    if record.get("value") is not None
                ]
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
                        "attributes": candidate_attributes,
                        "source_catalog_attributes": selected_candidate.get("attributes") or {},
                        "canonical_catalog_attributes": selected_candidate.get("canonical_attributes") or {},
                        "supplier_offers": [offer_record],
                        "supplier_offer": offer_record,
                        "supplier_candidate_evaluation": selected_evaluation,
                        "document_ids": [],
                        "ports": [],
                        "record_status": "SUPPLIER_CANDIDATE_UNVERIFIED",
                        "selection_status": "CANDIDATE",
                        "provenance": {
                            "provider": selected_candidate.get("provider"),
                            "query": st.session_state.get("inverse_supplier_query_used"),
                            "datasheet_url": selected_candidate.get("datasheet_url"),
                            "product_url": selected_candidate.get("product_url"),
                            "retrieved_at_utc": selected_candidate.get("retrieved_at_utc"),
                            "delivery_country": selected_candidate.get("delivery_country") or country_code,
                            "delivery_confirmed": selected_candidate.get("delivery_confirmed") is True,
                        },
                    }
                    message = f"Candidato incorporado: {component_id}."
                else:
                    component = components[component_id]
                    offers = list(component.get("supplier_offers") or [])
                    offer_signature = (
                        offer_record.get("provider"),
                        offer_record.get("seller"),
                        offer_record.get("distributor_part_number"),
                        offer_record.get("quote_reference"),
                        offer_record.get("product_url"),
                        str(offer_record.get("price_breaks")),
                        str(offer_record.get("stock_quantity")),
                    )
                    old_signatures = {
                        (
                            item.get("provider"), item.get("seller"), item.get("distributor_part_number"),
                            item.get("quote_reference"), item.get("product_url"),
                            str(item.get("price_breaks")), str(item.get("stock_quantity")),
                        )
                        for item in offers
                    }
                    if offer_signature not in old_signatures:
                        offers.append(offer_record)
                        component["supplier_offers"] = offers
                        component["supplier_offer"] = offer_record
                        component["supplier_candidate_evaluation"] = selected_evaluation
                    message = f"Oferta añadida al componente existente {component_id}."
                st.session_state["ese_components"] = components
                active_slot = st.session_state.get("inverse_supplier_active_slot")
                if active_slot in {slot_id for _, _, slot_id in _ROLE_SLOTS}:
                    st.session_state["inverse_supplier_pending_slot_assignment"] = {
                        "slot_id": active_slot,
                        "component_id": component_id,
                    }
                st.success(message + " Verifica el MPN y la ficha OEM antes de seleccionarlo.")
                st.rerun()

    def refresh_live_results() -> None:
        config = st.session_state.get("inverse_supplier_search_config")
        if not auto_refresh or not config:
            return
        last_refresh_raw = st.session_state.get("inverse_supplier_last_refresh_utc")
        if last_refresh_raw:
            try:
                last_refresh = datetime.fromisoformat(last_refresh_raw)
                elapsed = (datetime.now(timezone.utc) - last_refresh).total_seconds()
            except ValueError:
                elapsed = float("inf")
        else:
            elapsed = float("inf")
        if elapsed < refresh_interval:
            return
        refresh_config = {**config, "refresh_details": False}
        found, errors = _fetch_supplier_candidates(**refresh_config)
        manual_results = [
            item for item in st.session_state.get("inverse_supplier_results", [])
            if item.get("manual_quote")
        ]
        st.session_state["inverse_supplier_results"] = found + manual_results
        st.session_state["inverse_supplier_errors"] = errors
        st.session_state["inverse_supplier_last_refresh_utc"] = datetime.now(timezone.utc).isoformat()

    live_interval = int(refresh_interval) if auto_refresh else None

    @st.fragment(run_every=live_interval, key="inverse-supplier-live-refresh")
    def live_supplier_results() -> None:
        refresh_live_results()
        render_candidate_cards()
        if st.session_state.get("inverse_supplier_last_refresh_utc"):
            st.caption("Última consulta API (UTC): " + st.session_state["inverse_supplier_last_refresh_utc"])

    live_supplier_results()


def _add_design_constraint() -> None:
    variables = get_solar_variables()
    attributes = {item["id"]: item for item in get_attributes()}
    by_label = {
        f"{item.get('label', item['id'])} · {item['id']} [{item.get('unit') or '—'}]": item
        for item in variables
    }
    with st.form("inverse-hard-soft-constraint", clear_on_submit=True):
        st.markdown("**Límite o valor permitido/prohibido**")
        variable_label = st.selectbox("Variable", list(by_label), key="design-constraint-variable")
        definition = by_label[variable_label]
        attribute = attributes.get(definition["id"], {})
        value_type = attribute.get("value_type", "number")
        categorical = value_type not in {"number", "integer"}
        operators = ["==", "!=", "in", "not_in"] if categorical else [
            ">=", "<=", ">", "<", "==", "!=", "between"
        ]
        operator = st.selectbox("Operador", operators, key="design-constraint-operator")
        severity = st.radio(
            "Severidad",
            ["HARD", "SOFT"],
            horizontal=True,
            help="HARD descarta la configuración cuando falla; SOFT solo genera advertencia.",
        )
        if operator == "between":
            lower_col, upper_col = st.columns(2)
            lower_raw = lower_col.text_input("Límite inferior", key="design-constraint-lower")
            upper_raw = upper_col.text_input("Límite superior", key="design-constraint-upper")
            value_raw = ""
            values_raw = ""
        elif operator in {"in", "not_in"}:
            values_raw = st.text_input(
                "Valores separados por punto y coma",
                placeholder="Ej. LAGGING; UNITY",
                key="design-constraint-values",
            )
            value_raw = ""
            lower_raw = ""
            upper_raw = ""
        else:
            value_raw = st.text_input(
                f"Valor requerido ({definition.get('unit') or '—'})",
                key="design-constraint-value",
            )
            lower_raw = ""
            upper_raw = ""
            values_raw = ""
        submitted = st.form_submit_button("Añadir restricción al diseño")

    if not submitted:
        return

    variable_id = definition["id"]
    constraint: dict[str, Any] = {
        "constraint_id": f"USR-{len(st.session_state.get('inverse_design_constraints', [])) + 1:03d}",
        "variable_id": variable_id,
        "operator": operator,
        "unit": definition.get("unit") or attribute.get("unit") or "—",
        "severity": severity,
        "source": "USER_DESIGN_CONSTRAINT",
        "source_reference": "User-defined design envelope",
    }
    discrete = value_type == "integer"
    categorical = value_type not in {"number", "integer"}

    try:
        if operator == "between":
            lower = float(lower_raw.strip().replace(",", "."))
            upper = float(upper_raw.strip().replace(",", "."))
            if not math_is_finite(lower) or not math_is_finite(upper) or lower > upper:
                raise ValueError("Los límites deben ser finitos y el mínimo no puede superar al máximo.")
            if discrete and (not lower.is_integer() or not upper.is_integer()):
                raise ValueError("Una variable entera requiere límites enteros.")
            constraint.update(lower=int(lower) if discrete else lower, upper=int(upper) if discrete else upper)
        elif operator in {"in", "not_in"}:
            raw_values = [item.strip() for item in values_raw.split(";") if item.strip()]
            if not raw_values:
                raise ValueError("Debes indicar al menos un valor.")
            if categorical:
                parsed_values: list[Any] = raw_values
            else:
                parsed_values = [float(item.replace(",", ".")) for item in raw_values]
                if any(not math_is_finite(item) for item in parsed_values):
                    raise ValueError("La lista contiene un valor no finito.")
                if discrete and any(not item.is_integer() for item in parsed_values):
                    raise ValueError("Los valores permitidos para esta variable deben ser enteros.")
                if discrete:
                    parsed_values = [int(item) for item in parsed_values]
            constraint["values"] = parsed_values
        elif categorical:
            if not value_raw.strip():
                raise ValueError("El valor categórico es obligatorio.")
            constraint["value"] = value_raw.strip()
        else:
            value = float(value_raw.strip().replace(",", "."))
            if not math_is_finite(value):
                raise ValueError("El valor debe ser finito.")
            if discrete and (value < 1 or not value.is_integer()):
                raise ValueError("La variable representa una cantidad discreta: debe ser un entero ≥ 1.")
            constraint["value"] = int(value) if discrete else value
    except ValueError as exc:
        st.error(str(exc))
        return

    current = list(st.session_state.get("inverse_design_constraints", []))
    current.append(constraint)
    st.session_state["inverse_design_constraints"] = current
    st.session_state.pop("inverse_design_result", None)
    st.success(f"Restricción agregada: {variable_id} {operator}.")
    st.rerun()


def _render_design_constraints() -> list[dict[str, Any]]:
    constraints = list(st.session_state.get("inverse_design_constraints", []))
    label = f"Restricciones del proyecto · {len(constraints)}"
    with st.expander(label, expanded=False):
        _add_design_constraint()
        constraints = list(st.session_state.get("inverse_design_constraints", []))
        if constraints:
            labels = {item["id"]: item.get("label", item["id"]) for item in get_solar_variables()}
            rows = []
            for item in constraints:
                if item["operator"] == "between":
                    target = f"{item.get('lower')} – {item.get('upper')} {item.get('unit') or ''}"
                elif item["operator"] in {"in", "not_in"}:
                    target = "; ".join(str(value) for value in item.get("values", []))
                else:
                    target = f"{item.get('value')} {item.get('unit') or ''}"
                rows.append({
                    "Variable": labels.get(item["variable_id"], item["variable_id"]),
                    "Rango / límite": target,
                    "Severidad": item.get("severity"),
                })
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
            remove_id = st.selectbox(
                "Límite a retirar",
                [item["constraint_id"] for item in constraints],
                key="inverse-remove-design-constraint",
            )
            if st.button("Retirar límite", key="inverse-remove-design-constraint-button"):
                remaining = [item for item in constraints if item["constraint_id"] != remove_id]
                st.session_state["inverse_design_constraints"] = remaining
                st.session_state.pop("inverse_design_result", None)
                st.rerun()
    return list(st.session_state.get("inverse_design_constraints", []))


def _render_topology_factor_selectors(
    selected_components: dict[str, dict[str, Any]],
    constraints: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Select PV and battery Ns×Np independently; inverter AC topology is not a PV array."""
    definitions = (
        ("pv_module", "Campo fotovoltaico", "series_module_count", "parallel_string_count"),
        ("battery", "Banco de baterías", "battery_modules_series_count", "battery_strings_parallel_count"),
    )
    topology_values: dict[str, dict[str, Any]] = {}
    for component_type, label, series_variable, parallel_variable in definitions:
        component = next(
            (
                item for item in selected_components.values()
                if item.get("component_type_id") == component_type
            ),
            None,
        )
        if component is None:
            continue
        quantity = component.get("quantity", 1)
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1:
            st.error(f"{label}: la cantidad física debe ser un entero positivo.")
            continue
        options = enumerate_series_parallel_topologies(
            quantity,
            series_variable=series_variable,
            parallel_variable=parallel_variable,
            constraints=constraints,
        )
        st.markdown(f"**{label} · {quantity} unidades**")
        if not options:
            st.error("Sin combinación entera que satisfaga las restricciones HARD de este subsistema.")
            continue
        choices: list[tuple[int, int] | None] = [None] + [
            (item["series_count"], item["parallel_count"])
            for item in options
        ]
        selected_choice = st.selectbox(
            f"Ns × Np · {label}",
            choices,
            format_func=lambda value: "Sin decidir" if value is None else f"{value[0]}S × {value[1]}P",
            key=f"inverse-topology-choice-{component_type}",
            help="La cantidad física debe coincidir con Ns × Np. Las restricciones OEM se evalúan por separado.",
        )
        if selected_choice is None:
            continue
        series_count, parallel_count = selected_choice
        topology_unit = "1" if component_type == "battery" else "—"
        topology_values[series_variable] = {
            "value": series_count,
            "unit": topology_unit,
            "verification_status": "USER_DECLARED",
            "provenance": {
                "method": "integer factor pair of selected commercial quantity",
                "component_id": component.get("component_id"),
                "commercial_quantity": quantity,
            },
        }
        topology_values[parallel_variable] = {
            "value": parallel_count,
            "unit": topology_unit,
            "verification_status": "USER_DECLARED",
            "provenance": {
                "method": "integer factor pair of selected commercial quantity",
                "component_id": component.get("component_id"),
                "commercial_quantity": quantity,
            },
        }
        st.caption(f"{quantity} unidades · {series_count}S × {parallel_count}P · pendiente de validación OEM")

    # Inverters are conversion equipment on the AC side, not modules in a PV string.
    inverter = next(
        (item for item in selected_components.values() if item.get("component_type_id") == "inverter"),
        None,
    )
    if inverter is not None:
        quantity = inverter.get("quantity", 1)
        manufacturer = str(inverter.get("manufacturer") or "")
        model = str(inverter.get("model") or "")
        st.markdown(f"**Banco de inversores · {quantity} unidad(es) físicas**")
        if quantity == 1:
            st.info(
                "1 inversor independiente. No se asigna Ns/Np a partir de los strings FV; "
                "el acoplamiento FV ocurre en la entrada MPPT/DC y la salida del inversor se valida en AC."
            )
        elif manufacturer.casefold() == "epever" and model.casefold() == "ip500-12-plus":
            st.error(
                "El IP500-12-Plus se debe utilizar como unidad independiente. "
                "El manual OEM prohíbe conectar varias unidades en serie o paralelo."
            )
        else:
            st.warning(
                "La cantidad física no autoriza conexión múltiple. El motor registra 1S × Np como "
                "hipótesis de trabajo, pero bloquea su aprobación hasta verificar sincronización, "
                "reparto de carga y máximo de unidades en documentación OEM de la variante exacta."
            )
    return topology_values


def _attach_engineering_validation(
    result: dict[str, Any],
    *,
    constraints: list[dict[str, Any]],
    selected_components: dict[str, dict[str, Any]],
    review_gates: list[dict[str, Any]],
) -> dict[str, Any]:
    values = result.get("values", {})
    constraint_report = evaluate_design_constraints(values, constraints)
    quantity_report = validate_component_quantity_topology(selected_components, values)
    review_report = evaluate_topology_review_gates(values, review_gates)
    totals = calculate_series_parallel_totals(values)
    readiness = evaluate_system_engineering_readiness(
        selected_components=selected_components,
        values=values,
        equations=result.get("equations", []),
        quantity_checks=quantity_report,
        topology_review=review_report,
        country=st.session_state.get("ese_project", {}).get("country"),
    )
    readiness = attach_engineering_study_results(
        readiness,
        st.session_state.get("ese_project", {}).get("engineering_studies", {}),
        selected_components,
    )

    quantity_failures = sum(item.get("status") == "FAIL" for item in quantity_report)
    quantity_holds = sum(item.get("status") == "HOLD" for item in quantity_report)
    review_holds = sum(
        item.get("evaluation_status", item.get("status")) == "HOLD"
        for item in review_report
    )
    any_hard_fail = constraint_report["status"] == "FAIL" or quantity_failures > 0
    any_hold = (
        constraint_report["status"] == "HOLD"
        or quantity_holds > 0
        or review_holds > 0
        or result.get("pending_discrete_choices")
    )
    result["design_constraints"] = constraint_report
    result["component_quantity_validation"] = {
        "status": "FAIL" if quantity_failures else "HOLD" if quantity_holds else "PASS",
        "results": quantity_report,
    }
    result["oem_topology_review"] = review_report
    result["topology_totals"] = totals
    result["engineering_readiness"] = readiness

    statuses = [
        readiness.get("overall_status", "HOLD"),
        "FAIL" if any_hard_fail else "PASS",
        "HOLD" if any_hold else "PASS",
    ]
    priority = {"PASS": 0, "WARNING": 1, "HOLD": 2, "FAIL": 3}
    result["engineering_status"] = max(statuses, key=lambda item: priority.get(item, 2))
    return result


def _attach_country_context(
    products: list[dict[str, Any]],
    *,
    provider: str,
    country: str,
    currency: str,
) -> list[dict[str, Any]]:
    for product in products:
        product["market_context_country"] = country if provider == "Nexar / Octopart" else None
        product["market_context_currency"] = currency if provider == "Nexar / Octopart" else None
        product["delivery_country"] = country
        product["delivery_status"] = (
            "REGIONAL_INVENTORY_CONTEXT_ONLY"
            if provider == "Nexar / Octopart"
            else "DELIVERY_NOT_CONFIRMED_BY_SEARCH_API"
        )
        product["delivery_confirmed"] = False
    return products


def _fetch_supplier_candidates(
    *,
    query: str,
    exact_mpn: str,
    sources: list[str],
    credentials: SupplierCredentials,
    limit: int,
    country: str,
    currency: str,
    refresh_details: bool = True,
) -> tuple[list[dict[str, Any]], list[str]]:
    found: list[dict[str, Any]] = []
    errors: list[str] = []
    for source in sources:
        try:
            if source == "Mouser":
                if not credentials.mouser_api_key:
                    errors.append("Mouser: falta MOUSER_API_KEY.")
                    continue
                if exact_mpn.strip():
                    products = search_mouser_part_number(
                        exact_mpn,
                        api_key=credentials.mouser_api_key,
                        limit=limit,
                    )
                else:
                    products = search_mouser(
                        query,
                        api_key=credentials.mouser_api_key,
                        limit=limit,
                    )
                found.extend(_attach_country_context(products, provider="Mouser", country=country, currency=currency))
            elif source == "Nexar / Octopart":
                if not credentials.nexar_client_id or not credentials.nexar_client_secret:
                    errors.append("Nexar: faltan NEXAR_CLIENT_ID / NEXAR_CLIENT_SECRET.")
                    continue
                products = search_nexar(
                    exact_mpn.strip() or query,
                    client_id=credentials.nexar_client_id,
                    client_secret=credentials.nexar_client_secret,
                    country=country,
                    currency=currency,
                    limit=limit,
                    exact_mpn=bool(exact_mpn.strip()),
                )
                found.extend(_attach_country_context(products, provider="Nexar / Octopart", country=country, currency=currency))
            elif source == "DigiKey":
                if not credentials.digikey_client_id or not credentials.digikey_client_secret:
                    errors.append("DigiKey: faltan DIGIKEY_CLIENT_ID / DIGIKEY_CLIENT_SECRET.")
                    continue
                products = search_digikey(
                    exact_mpn.strip() or query,
                    client_id=credentials.digikey_client_id,
                    client_secret=credentials.digikey_client_secret,
                    destination_country=country,
                    currency=currency,
                    limit=limit,
                    exact_mpn=bool(exact_mpn.strip()),
                    refresh_details=refresh_details,
                )
                found.extend(products)
        except Exception as exc:
            errors.append(f"{source}: {type(exc).__name__}: {exc}")
    return found, errors


def _build_live_selection_preview(
    components: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Rebuild the current equation state from widget selections before rendering filters."""
    selected_ids: dict[str, str] = {}
    selected_records: dict[str, dict[str, Any]] = {}
    stored_quantities = st.session_state.get("inverse_component_quantities", {})

    for _, _, slot_id in _ROLE_SLOTS:
        component_id = st.session_state.get(f"inverse-anchor-{slot_id}")
        if component_id not in components:
            continue
        component = components[component_id]
        raw_quantity = st.session_state.get(
            f"inverse-quantity-{slot_id}",
            stored_quantities.get(slot_id, component.get("quantity", 1)),
        )
        try:
            quantity = int(raw_quantity)
        except (TypeError, ValueError):
            quantity = 0
        selected_ids[slot_id] = component_id
        selected_records[slot_id] = {**component, "quantity": quantity}

    component_values, component_conflicts = _selected_component_values(
        components, selected_ids
    )
    manual_values = _manual_values()
    known_values, manual_conflicts = merge_design_inputs(
        component_values, manual_values
    )
    topology_seed = derive_selected_topology_values(selected_records)
    known_values, topology_conflicts = merge_design_inputs(
        known_values, topology_seed
    )

    attribute_units = {
        item.get("id"): item.get("unit") or "—"
        for item in get_attributes()
        if item.get("id")
    }
    topology_definitions = (
        (
            "pv_module",
            "series_module_count",
            "parallel_string_count",
        ),
        (
            "battery",
            "battery_modules_series_count",
            "battery_strings_parallel_count",
        ),
        (
            "inverter",
            "inverter_units_series_count",
            "inverter_units_parallel_count",
        ),
    )
    topology_choices: dict[str, dict[str, Any]] = {}
    for component_type, series_variable, parallel_variable in topology_definitions:
        choice = st.session_state.get(
            f"inverse-topology-choice-{component_type}"
        )
        if not isinstance(choice, (tuple, list)) or len(choice) != 2:
            continue
        for variable_id, value in zip(
            (series_variable, parallel_variable), choice
        ):
            topology_choices[variable_id] = {
                "value": int(value),
                "unit": attribute_units.get(variable_id, "—"),
                "verification_status": "USER_DECLARED",
                "provenance": {
                    "method": "live selection filter preview",
                    "component_type_id": component_type,
                },
            }

    known_values, topology_choice_conflicts = merge_design_inputs(
        known_values, topology_choices
    )
    conflicts = (
        component_conflicts
        + manual_conflicts
        + topology_conflicts
        + topology_choice_conflicts
    )
    if conflicts:
        return {
            "values": known_values,
            "preview_status": "HOLD",
            "preview_conflicts": conflicts,
        }

    inverse_targets: dict[str, str] = {}
    for formula in get_equation_inventory():
        equation_id = formula["id"]
        output_id = formula["output"]
        output = known_values.get(output_id)
        if not isinstance(output, dict) or output.get("value") is None:
            continue
        missing = [
            name
            for name in formula.get("inputs", [])
            if not isinstance(known_values.get(name), dict)
            or known_values[name].get("value") is None
        ]
        available = [
            name
            for name in get_inverse_targets(equation_id)
            if name in missing
        ]
        selected_target = st.session_state.get(f"inverse-choice-{equation_id}")
        if selected_target in available:
            inverse_targets[equation_id] = selected_target

    preview = run_inverse_design(
        known_values,
        inverse_targets or None,
        discrete_choices=st.session_state.get("inverse_discrete_choices", {}),
    )
    preview["preview_status"] = "READY"
    preview["preview_conflicts"] = []
    return preview


def _component_attribute_records(component: dict[str, Any]) -> dict[str, dict[str, Any]]:
    raw = component.get("attributes") or []
    if isinstance(raw, dict):
        return {
            str(name): (dict(value) if isinstance(value, dict) else {"value": value})
            for name, value in raw.items()
        }
    records: dict[str, dict[str, Any]] = {}
    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            name = item.get("attribute_id") or item.get("name") or item.get("id")
            if name:
                records[str(name)] = dict(item)
    return records


def _component_illustration_svg(component_type: str, *, slot_id: str | None = None) -> str:
    """Local category illustration used when an external MPN photo is absent/unreachable."""
    drawings = {
        "pv_module": """
          <rect x="245" y="18" width="150" height="204" rx="7" fill="#152C48" stroke="#73879B" stroke-width="5"/>
          <path d="M295 18V222 M345 18V222 M245 59H395 M245 100H395 M245 141H395 M245 182H395" stroke="#78A6CB" stroke-width="2"/>
          <rect x="255" y="8" width="15" height="9" rx="2" fill="#AAB5C0"/>
          <rect x="370" y="8" width="15" height="9" rx="2" fill="#AAB5C0"/>
          <text x="320" y="238" text-anchor="middle" font-size="11" fill="#637487">PV MODULE</text>
        """,
        "mppt_controller": """
          <rect x="235" y="12" width="170" height="208" rx="18" fill="#E8EDF2" stroke="#64748B" stroke-width="5"/>
          <rect x="260" y="38" width="120" height="64" rx="6" fill="#155B91" stroke="#8CA7BB" stroke-width="4"/>
          <rect x="274" y="51" width="92" height="38" rx="3" fill="#9FD5E8"/>
          <path d="M284 74h18l8-12 9 18 8-7h27" stroke="#17638A" stroke-width="3" fill="none"/>
          <g fill="#256A9D"><circle cx="274" cy="126" r="9"/><circle cx="302" cy="126" r="9"/><circle cx="330" cy="126" r="9"/><circle cx="358" cy="126" r="9"/></g>
          <rect x="270" y="157" width="100" height="28" rx="5" fill="#256A9D"/>
          <text x="320" y="176" fill="white" text-anchor="middle" font-size="13" font-weight="700">MPPT</text>
          <path d="M225 45h10 M225 185h10 M405 45h10 M405 185h10" stroke="#334155" stroke-width="8"/>
        """,
        "battery": """
          <rect x="115" y="65" width="410" height="132" rx="18" fill="#303B48" stroke="#697887" stroke-width="5"/>
          <rect x="155" y="49" width="52" height="18" rx="5" fill="#C7CDD4" stroke="#586474" stroke-width="3"/>
          <rect x="430" y="49" width="52" height="18" rx="5" fill="#C7CDD4" stroke="#586474" stroke-width="3"/>
          <circle cx="181" cy="49" r="8" fill="#A72D2D"/><circle cx="456" cy="49" r="8" fill="#252A30"/>
          <rect x="150" y="91" width="340" height="78" rx="8" fill="#E5E9ED"/>
          <rect x="150" y="91" width="340" height="20" rx="6" fill="#1B5B72"/>
          <text x="320" y="106" fill="white" text-anchor="middle" font-size="12" font-weight="700">LiFePO₄ · BESS</text>
          <text x="320" y="137" fill="#263849" text-anchor="middle" font-size="23" font-weight="700">12.8 V · 100 Ah</text>
          <text x="320" y="155" fill="#526273" text-anchor="middle" font-size="11">ILUSTRACIÓN DE CATEGORÍA</text>
        """,
        "inverter_main": """
          <rect x="100" y="62" width="440" height="132" rx="22" fill="#D8DEE5" stroke="#768493" stroke-width="5"/>
          <rect x="115" y="80" width="72" height="94" rx="10" fill="#B8C2CC"/>
          <path d="M132 93h38 M132 103h38 M132 113h38 M132 123h38 M132 133h38 M132 143h38" stroke="#7B8794" stroke-width="3"/>
          <rect x="245" y="82" width="160" height="76" rx="12" fill="#F5F7F9" stroke="#97A4B1" stroke-width="3"/>
          <rect x="267" y="96" width="73" height="34" rx="4" fill="#135C91"/>
          <path d="M276 113h13l7-8 9 16 9-8h17" stroke="#C1E5F4" stroke-width="2.6" fill="none"/>
          <circle cx="370" cy="113" r="10" fill="#667788"/>
          <rect x="433" y="90" width="83" height="64" rx="8" fill="#B7C1CA"/>
          <path d="M449 101h50 M449 113h50 M449 125h50 M449 137h50" stroke="#64748B" stroke-width="3"/>
          <circle cx="140" cy="202" r="8" fill="#B52B2B"/><circle cx="170" cy="202" r="8" fill="#262B31"/>
          <text x="320" y="224" text-anchor="middle" font-size="11" fill="#637487">DC / AC · 500 W</text>
        """,
        "inverter": """
          <rect x="100" y="62" width="440" height="132" rx="22" fill="#D8DEE5" stroke="#768493" stroke-width="5"/>
          <rect x="115" y="80" width="72" height="94" rx="10" fill="#B8C2CC"/>
          <path d="M132 93h38 M132 103h38 M132 113h38 M132 123h38 M132 133h38 M132 143h38" stroke="#7B8794" stroke-width="3"/>
          <rect x="245" y="82" width="160" height="76" rx="12" fill="#F5F7F9" stroke="#97A4B1" stroke-width="3"/>
          <rect x="267" y="96" width="73" height="34" rx="4" fill="#135C91"/>
          <path d="M276 113h13l7-8 9 16 9-8h17" stroke="#C1E5F4" stroke-width="2.6" fill="none"/>
          <circle cx="370" cy="113" r="10" fill="#667788"/>
          <rect x="433" y="90" width="83" height="64" rx="8" fill="#B7C1CA"/>
          <path d="M449 101h50 M449 113h50 M449 125h50 M449 137h50" stroke="#64748B" stroke-width="3"/>
          <circle cx="140" cy="202" r="8" fill="#B52B2B"/><circle cx="170" cy="202" r="8" fill="#262B31"/>
          <text x="320" y="224" text-anchor="middle" font-size="11" fill="#637487">DC / AC · 500 W</text>
        """,
        "energy_controller": """
          <rect x="113" y="53" width="414" height="150" rx="15" fill="#DDE6EB" stroke="#738594" stroke-width="5"/>
          <rect x="145" y="78" width="105" height="94" rx="8" fill="#263F52"/>
          <text x="197" y="119" fill="#E8F0F4" font-size="21" font-weight="700" text-anchor="middle">EMS</text>
          <text x="197" y="143" fill="#C6D8E2" font-size="10" text-anchor="middle">ENERGY CONTROL</text>
          <g fill="#3F7D68"><circle cx="292" cy="92" r="9"/><circle cx="292" cy="126" r="9"/><circle cx="292" cy="160" r="9"/></g>
          <path d="M250 92h31 M250 126h31 M250 160h31" stroke="#6B8391" stroke-width="4"/>
          <rect x="328" y="78" width="168" height="94" rx="8" fill="#F4F7F9" stroke="#9AABB6" stroke-width="3"/>
          <path d="M345 145l28-34 26 14 32-34 48 19" stroke="#3382A0" stroke-width="4" fill="none"/>
          <text x="320" y="233" fill="#526578" font-size="12" font-weight="700" text-anchor="middle">EMS · LOAD / SOC / PV DISPATCH</text>
        """,
        "industrial_iot_gateway": """
          <rect x="115" y="62" width="410" height="132" rx="14" fill="#DCE4EA" stroke="#738495" stroke-width="5"/>
          <rect x="145" y="82" width="105" height="88" rx="6" fill="#243B4B"/>
          <text x="197" y="118" text-anchor="middle" fill="#D8E7EF" font-size="13" font-weight="700">IoT</text>
          <text x="197" y="139" text-anchor="middle" fill="#D8E7EF" font-size="10">GATEWAY</text>
          <rect x="275" y="84" width="58" height="34" rx="4" fill="#334F62"/>
          <rect x="342" y="84" width="58" height="34" rx="4" fill="#334F62"/>
          <rect x="409" y="84" width="82" height="34" rx="4" fill="#334F62"/>
          <text x="304" y="106" text-anchor="middle" fill="#F0F4F7" font-size="9">ETH</text>
          <text x="371" y="106" text-anchor="middle" fill="#F0F4F7" font-size="9">RS-485</text>
          <text x="450" y="106" text-anchor="middle" fill="#F0F4F7" font-size="9">CAN</text>
          <g fill="#1A8A63"><circle cx="287" cy="146" r="6"/><circle cx="312" cy="146" r="6"/><circle cx="337" cy="146" r="6"/></g>
          <path d="M275 162h216" stroke="#96A4B0" stroke-width="4" stroke-linecap="round"/>
          <text x="320" y="218" text-anchor="middle" fill="#637487" font-size="11">PASARELA COMERCIAL · ILUSTRACIÓN</text>
        """,
        "ac_meter": """
          <rect x="245" y="15" width="150" height="205" rx="13" fill="#F2F4F6" stroke="#8B99A8" stroke-width="5"/>
          <rect x="262" y="34" width="116" height="26" rx="4" fill="#155B91"/>
          <text x="320" y="52" text-anchor="middle" fill="white" font-size="14" font-weight="700">kWh METER</text>
          <rect x="264" y="73" width="112" height="57" rx="5" fill="#263B4A"/>
          <rect x="275" y="83" width="90" height="36" rx="3" fill="#BFE2B7"/>
          <text x="320" y="107" text-anchor="middle" fill="#25432D" font-size="17" font-weight="700">000.00</text>
          <circle cx="320" cy="151" r="10" fill="#7B8794"/>
          <g fill="#B7C0CA"><rect x="265" y="4" width="20" height="14" rx="2"/><rect x="355" y="4" width="20" height="14" rx="2"/><rect x="265" y="217" width="20" height="14" rx="2"/><rect x="355" y="217" width="20" height="14" rx="2"/></g>
          <text x="320" y="185" text-anchor="middle" fill="#536272" font-size="12">DIN · 1P</text>
        """,

        "rs485_mppt": """
          <rect x="120" y="55" width="400" height="132" rx="15" fill="#1C654B" stroke="#6D9885" stroke-width="5"/>
          <rect x="140" y="75" width="95" height="48" rx="6" fill="#D9C28C" stroke="#816F43" stroke-width="3"/>
          <g fill="#A98C52"><circle cx="158" cy="91" r="5"/><circle cx="181" cy="91" r="5"/><circle cx="204" cy="91" r="5"/><circle cx="158" cy="108" r="5"/><circle cx="181" cy="108" r="5"/><circle cx="204" cy="108" r="5"/></g>
          <rect x="270" y="81" width="102" height="80" rx="8" fill="#252E38" stroke="#8B9AA7" stroke-width="3"/>
          <text x="321" y="124" text-anchor="middle" fill="#DAE4EA" font-size="14" font-weight="700">RS-485</text>
          <rect x="410" y="74" width="82" height="94" rx="5" fill="#D5D9DD" stroke="#82909B" stroke-width="3"/>
          <g fill="#B6BEC5"><rect x="420" y="85" width="62" height="12" rx="2"/><rect x="420" y="105" width="62" height="12" rx="2"/><rect x="420" y="125" width="62" height="12" rx="2"/><rect x="420" y="145" width="62" height="12" rx="2"/></g>
          <text x="320" y="211" text-anchor="middle" fill="#637487" font-size="11">TRANSCEPTOR AISLADO · ILUSTRACIÓN</text>
        """,
    }

    drawings.update({
        "cable": """<path d="M70 78C150 20 230 20 310 78S470 136 570 78" stroke="#C53636" stroke-width="28" stroke-linecap="round" fill="none"/><path d="M70 165C150 107 230 107 310 165S470 223 570 165" stroke="#27313A" stroke-width="28" stroke-linecap="round" fill="none"/><text x="320" y="238" fill="#526578" font-size="13" font-weight="700" text-anchor="middle">CABLE DC · mm² / AWG · + / −</text>""",
        "dc_fuse": """<path d="M75 125h110 M455 125h110" stroke="#83919D" stroke-width="15" stroke-linecap="round"/><rect x="185" y="80" width="270" height="90" rx="42" fill="#E8ECEF" stroke="#8795A1" stroke-width="5"/><path d="M220 125h48l22-25 30 50 28-50 28 50 23-25h21" stroke="#BA7E39" stroke-width="5" fill="none"/><text x="320" y="220" fill="#526578" font-size="13" text-anchor="middle">DC FUSE · I²t / AIC</text>""",
        "dc_circuit_breaker": """<rect x="202" y="28" width="236" height="188" rx="13" fill="#E7EBEF" stroke="#7B8997" stroke-width="5"/><rect x="222" y="48" width="88" height="145" rx="7" fill="#CCD4DB" stroke="#7C8C99" stroke-width="3"/><rect x="330" y="48" width="88" height="145" rx="7" fill="#CCD4DB" stroke="#7C8C99" stroke-width="3"/><rect x="241" y="91" width="50" height="64" rx="8" fill="#273B4B"/><rect x="349" y="91" width="50" height="64" rx="8" fill="#273B4B"/><path d="M266 101v44 M374 101v44" stroke="#E4EAF0" stroke-width="8"/><text x="320" y="237" fill="#526578" font-size="13" text-anchor="middle">DC MCB · 2P · CURVE / Icu</text>""",
        "circuit_breaker": """<rect x="201" y="28" width="238" height="190" rx="13" fill="#E7EBEF" stroke="#7B8997" stroke-width="5"/><g fill="#CCD4DB" stroke="#7C8C99" stroke-width="3"><rect x="222" y="48" width="88" height="145" rx="7"/><rect x="330" y="48" width="88" height="145" rx="7"/></g><g fill="#273B4B"><rect x="241" y="91" width="50" height="64" rx="8"/><rect x="349" y="91" width="50" height="64" rx="8"/></g><path d="M266 101v44 M374 101v44" stroke="#E4EAF0" stroke-width="8"/><text x="320" y="237" fill="#526578" font-size="13" text-anchor="middle">MCB · AC/DC · POLOS / CURVA</text>""",
        "ac_circuit_breaker": """<rect x="200" y="28" width="240" height="190" rx="13" fill="#E8EDF1" stroke="#7A8996" stroke-width="5"/><rect x="219" y="48" width="89" height="145" rx="7" fill="#D9E1E7" stroke="#8997A3" stroke-width="3"/><rect x="332" y="48" width="89" height="145" rx="7" fill="#D9E1E7" stroke="#8997A3" stroke-width="3"/><rect x="240" y="91" width="47" height="64" rx="8" fill="#30495B"/><rect x="353" y="91" width="47" height="64" rx="8" fill="#30495B"/><path d="M263 101v44 M376 101v44" stroke="#F0F3F5" stroke-width="8" stroke-linecap="round"/><path d="M229 67h68 M343 67h68" stroke="#599A78" stroke-width="5"/><text x="320" y="237" fill="#526578" font-size="13" text-anchor="middle">AC MCB · 2P · C6 A</text>""",
        "ac_cabling": """<path d="M74 80C150 22 230 22 310 80S470 138 566 80" fill="none" stroke="#8F603E" stroke-width="28" stroke-linecap="round"/><path d="M74 168C150 110 230 110 310 168S470 226 566 168" fill="none" stroke="#356D9C" stroke-width="28" stroke-linecap="round"/><path d="M74 80C150 22 230 22 310 80S470 138 566 80" fill="none" stroke="#D9A784" stroke-width="3"/><path d="M74 168C150 110 230 110 310 168S470 226 566 168" fill="none" stroke="#90B9DB" stroke-width="3"/><text x="320" y="239" fill="#526578" font-size="13" font-weight="700" text-anchor="middle">AC CONDUCTORS · L (BROWN) / N (BLUE)</text>""",
        "disconnect_switch": """<rect x="178" y="26" width="284" height="192" rx="23" fill="#263342" stroke="#758493" stroke-width="5"/><circle cx="320" cy="119" r="76" fill="#D8E0E7" stroke="#7B8A98" stroke-width="6"/><circle cx="320" cy="119" r="52" fill="#304A5E"/><path d="M320 119L368 75" stroke="#D8E0E7" stroke-width="17" stroke-linecap="round"/><circle cx="320" cy="119" r="12" fill="#8EA0AE"/><text x="320" y="243" fill="#526578" font-size="13" text-anchor="middle">BATTERY ISOLATOR · POLES / VOLTAGE / CURRENT</text>""",
        "busbar": """<rect x="74" y="91" width="492" height="82" rx="13" fill="#252F39" stroke="#72818E" stroke-width="5"/><rect x="100" y="111" width="440" height="37" rx="7" fill="#B69B6A" stroke="#8D754B" stroke-width="3"/><g fill="#E5E9EC" stroke="#71808C" stroke-width="3"><circle cx="132" cy="129" r="10"/><circle cx="181" cy="129" r="10"/><circle cx="230" cy="129" r="10"/><circle cx="279" cy="129" r="10"/><circle cx="328" cy="129" r="10"/><circle cx="377" cy="129" r="10"/><circle cx="426" cy="129" r="10"/><circle cx="475" cy="129" r="10"/></g><text x="320" y="224" fill="#526578" font-size="13" text-anchor="middle">DC BUSBAR · + / − · 150 A</text>""",
        "distribution_board": """<rect x="178" y="17" width="284" height="202" rx="15" fill="#E7ECEF" stroke="#82909C" stroke-width="5"/><rect x="202" y="42" width="236" height="143" rx="9" fill="#F8FAFB" stroke="#A1ADB7" stroke-width="3"/><g fill="#D6DEE4" stroke="#8795A0" stroke-width="2"><rect x="219" y="62" width="42" height="91"/><rect x="273" y="62" width="42" height="91"/><rect x="327" y="62" width="42" height="91"/><rect x="381" y="62" width="42" height="91"/></g><g fill="#354D60"><rect x="232" y="82" width="16" height="34"/><rect x="286" y="82" width="16" height="34"/><rect x="340" y="82" width="16" height="34"/><rect x="394" y="82" width="16" height="34"/></g><text x="320" y="240" fill="#526578" font-size="13" text-anchor="middle">DIN ENCLOSURE · 8 MODULES · IP65</text>""",
        "bms": """<rect x="111" y="52" width="418" height="150" rx="15" fill="#203F37" stroke="#6A9184" stroke-width="5"/><rect x="139" y="78" width="104" height="92" rx="8" fill="#D9C48D" stroke="#927B4D" stroke-width="3"/><g fill="#927B4D"><circle cx="162" cy="100" r="6"/><circle cx="190" cy="100" r="6"/><circle cx="218" cy="100" r="6"/><circle cx="162" cy="135" r="6"/><circle cx="190" cy="135" r="6"/><circle cx="218" cy="135" r="6"/></g><rect x="276" y="77" width="210" height="95" rx="9" fill="#273542" stroke="#8D9BA5" stroke-width="3"/><text x="381" y="119" text-anchor="middle" fill="#DDE8E2" font-size="23" font-weight="700">BMS</text><text x="381" y="145" text-anchor="middle" fill="#B8D0C6" font-size="12">CELL CONTROL</text><text x="320" y="230" fill="#526578" font-size="12" text-anchor="middle">BMS INTEGRADO · EXTERNO NO REQUERIDO</text>""",
        "combiner_box": """<rect x="127" y="27" width="386" height="188" rx="16" fill="#E7ECEF" stroke="#7D8C98" stroke-width="5"/><rect x="155" y="53" width="330" height="133" rx="9" fill="#F8FAFB" stroke="#A1ADB7" stroke-width="3"/><g fill="#DAE2E7" stroke="#7E8E9A" stroke-width="3"><rect x="178" y="83" width="55" height="72"/><rect x="260" y="83" width="55" height="72"/><rect x="342" y="83" width="55" height="72"/><rect x="424" y="83" width="40" height="72"/></g><text x="320" y="239" fill="#526578" font-size="13" text-anchor="middle">PV STRING COMBINER · Np &gt; 1</text>""",
        "spd": """<rect x="224" y="20" width="192" height="196" rx="14" fill="#E8ECEF" stroke="#86949F" stroke-width="5"/><rect x="248" y="45" width="144" height="38" rx="6" fill="#CFDCE3"/><circle cx="320" cy="64" r="11" fill="#25946E"/><rect x="260" y="99" width="120" height="79" rx="9" fill="#334A5D"/><text x="320" y="132" fill="#F2F5F6" text-anchor="middle" font-size="22">SPD</text><text x="320" y="240" fill="#526578" font-size="12" text-anchor="middle">SURGE PROTECTION · Uc / Up</text>""",
        "rcd": """<rect x="202" y="21" width="236" height="196" rx="14" fill="#E9EDF0" stroke="#81909C" stroke-width="5"/><g fill="#D7E0E5" stroke="#8D9BA5" stroke-width="3"><rect x="222" y="42" width="86" height="148" rx="7"/><rect x="332" y="42" width="86" height="148" rx="7"/></g><g fill="#304659"><rect x="244" y="95" width="42" height="49" rx="6"/><rect x="354" y="95" width="42" height="49" rx="6"/></g><circle cx="265" cy="65" r="10" fill="#CF5E55"/><circle cx="375" cy="65" r="10" fill="#CF5E55"/><text x="320" y="241" fill="#526578" font-size="12" text-anchor="middle">RCD · EARTHING-DEPENDENT</text>""",
        "connector": """<rect x="72" y="77" width="188" height="96" rx="38" fill="#2E7BA4" stroke="#225975" stroke-width="5"/><rect x="380" y="77" width="188" height="96" rx="38" fill="#202E3A" stroke="#677987" stroke-width="5"/><path d="M72 104H42v42h30 M568 104h30v42h-30" fill="#E4E9ED" stroke="#8796A1" stroke-width="5"/><circle cx="250" cy="125" r="20" fill="#DCE5EA" stroke="#677C89" stroke-width="4"/><circle cx="390" cy="125" r="20" fill="#DCE5EA" stroke="#677C89" stroke-width="4"/><path d="M270 125h100" stroke="#B7A06D" stroke-width="7"/><text x="320" y="231" fill="#526578" font-size="13" text-anchor="middle">PV CONNECTOR PAIR · OEM MATCH</text>""",
        "terminal_block": """<rect x="91" y="74" width="458" height="108" rx="12" fill="#D6DEE4" stroke="#778894" stroke-width="5"/><g fill="#B9C4CC" stroke="#667A88" stroke-width="3"><rect x="118" y="55" width="78" height="145" rx="7"/><rect x="226" y="55" width="78" height="145" rx="7"/><rect x="334" y="55" width="78" height="145" rx="7"/><rect x="442" y="55" width="78" height="145" rx="7"/></g><g fill="#D0AA5E"><circle cx="157" cy="112" r="17"/><circle cx="265" cy="112" r="17"/><circle cx="373" cy="112" r="17"/><circle cx="481" cy="112" r="17"/></g><text x="320" y="233" fill="#526578" font-size="13" text-anchor="middle">RING LUG / TERMINAL · CRIMP CHECK</text>""",
        "protective_earth_bar": """<rect x="88" y="94" width="464" height="78" rx="13" fill="#244B3D" stroke="#6D9480" stroke-width="5"/><rect x="115" y="111" width="410" height="40" rx="8" fill="#BEA16C" stroke="#8B744E" stroke-width="3"/><g fill="#E5E9EC" stroke="#6E7D88" stroke-width="3"><circle cx="150" cy="131" r="10"/><circle cx="205" cy="131" r="10"/><circle cx="260" cy="131" r="10"/><circle cx="315" cy="131" r="10"/><circle cx="370" cy="131" r="10"/><circle cx="425" cy="131" r="10"/><circle cx="480" cy="131" r="10"/></g><text x="320" y="228" fill="#526578" font-size="13" text-anchor="middle">PE BAR · EQUIPOTENTIAL BONDING</text>""",
        "grounding_conductor": """<path d="M75 110C150 45 230 45 310 110S475 175 565 110" stroke="#E7C84F" stroke-width="30" fill="none" stroke-linecap="round"/><path d="M75 110C150 45 230 45 310 110S475 175 565 110" stroke="#25865F" stroke-width="13" fill="none" stroke-linecap="round" stroke-dasharray="20 14"/><text x="320" y="230" fill="#526578" font-size="13" text-anchor="middle">PROTECTIVE EARTH · SECTION HOLD</text>""",
        "protective_bonding_kit": """<path d="M110 99C180 42 238 42 310 99S450 155 530 99" stroke="#B99F6E" stroke-width="20" fill="none" stroke-linecap="round"/><path d="M110 110C180 53 238 53 310 110S450 166 530 110" stroke="#E2C991" stroke-width="5" fill="none" stroke-linecap="round"/><rect x="79" y="67" width="64" height="78" rx="8" fill="#CCD4DA" stroke="#758591" stroke-width="4"/><rect x="497" y="67" width="64" height="78" rx="8" fill="#CCD4DA" stroke="#758591" stroke-width="4"/><text x="320" y="229" fill="#526578" font-size="13" text-anchor="middle">EQUIPOTENTIAL BONDING</text>""",
        "earth_electrode": """<rect x="68" y="127" width="504" height="86" rx="8" fill="#C19B73"/><path d="M68 151h504 M68 180h504" stroke="#9D7652" stroke-width="4" stroke-dasharray="10 9"/><path d="M320 18v181" stroke="#AF7A40" stroke-width="17" stroke-linecap="round"/><path d="M320 18v181" stroke="#D3A05B" stroke-width="6" stroke-linecap="round"/><text x="320" y="239" fill="#526578" font-size="13" text-anchor="middle">EARTH ELECTRODE · RA MEASURED ON SITE</text>""",
        "electrical_load": """<path d="M320 20v35 M320 194v27" stroke="#566A78" stroke-width="7" stroke-linecap="round"/><path d="M278 106C278 71 296 54 320 54s42 17 42 52c0 21-12 30-19 48h-46c-7-18-19-27-19-48z" fill="#F4E8B8" stroke="#A18A55" stroke-width="5"/><path d="M294 150h52 M300 162h40 M306 174h28" stroke="#7B8790" stroke-width="5" stroke-linecap="round"/><text x="320" y="241" fill="#526578" font-size="13" text-anchor="middle">AC LOAD · CONTROLLED TEST</text>""",
        "dc_meter": """<rect x="205" y="20" width="230" height="204" rx="15" fill="#E8EDF0" stroke="#7E8D98" stroke-width="5"/><rect x="232" y="46" width="176" height="77" rx="7" fill="#263E4E"/><rect x="246" y="60" width="148" height="48" rx="4" fill="#D2E9C7"/><text x="320" y="91" fill="#315B3C" text-anchor="middle" font-size="24">12.80</text><text x="320" y="151" fill="#516777" text-anchor="middle" font-size="14">DC V / A / W / Wh</text><text x="320" y="243" fill="#526578" font-size="12" text-anchor="middle">DC ENERGY METER</text>""",
        "irradiance_sensor": """<circle cx="320" cy="82" r="52" fill="#E6B64E" stroke="#B58B38" stroke-width="4"/><g stroke="#D8AA47" stroke-width="6"><path d="M320 17V0 M320 147v17 M255 82h-20 M405 82h20 M274 36l-14-14 M366 36l14-14"/></g><rect x="209" y="111" width="222" height="53" rx="11" fill="#D8E1E8" stroke="#7D8C98" stroke-width="5"/><path d="M320 164v46 M282 210h76" stroke="#738491" stroke-width="7"/><text x="320" y="240" fill="#526578" font-size="12" text-anchor="middle">POA IRRADIANCE · W/m²</text>""",
        "temperature_sensor": """<rect x="298" y="23" width="44" height="147" rx="22" fill="#E8EDF0" stroke="#7D8D99" stroke-width="5"/><circle cx="320" cy="184" r="32" fill="#D85B4B" stroke="#91524C" stroke-width="5"/><rect x="311" y="57" width="18" height="123" rx="9" fill="#D85B4B"/><g stroke="#85939E" stroke-width="4"><path d="M346 58h20 M346 85h15 M346 112h20 M346 139h15"/></g><text x="320" y="241" fill="#526578" font-size="12" text-anchor="middle">TEMPERATURE PROBE · °C</text>""",
        "current_transformer": """<circle cx="320" cy="114" r="84" fill="#354B5C" stroke="#8596A2" stroke-width="10"/><circle cx="320" cy="114" r="46" fill="#F1F4F6" stroke="#9CAAB4" stroke-width="5"/><path d="M320 20v-12 M320 208v12 M226 114h-18 M414 114h18" stroke="#B9C4CB" stroke-width="9"/><text x="320" y="238" fill="#526578" font-size="13" text-anchor="middle">CT · RATIO / BURDEN / CLASS</text>""",
        "transformer": """<rect x="119" y="49" width="402" height="150" rx="12" fill="#D9E0E5" stroke="#7C8B97" stroke-width="5"/><g fill="none" stroke="#B47A39" stroke-width="9"><path d="M210 76c-30 0-30 93 0 93s30-93 0-93 M250 76c-30 0-30 93 0 93s30-93 0-93 M385 76c-30 0-30 93 0 93s30-93 0-93 M425 76c-30 0-30 93 0 93s30-93 0-93"/></g><rect x="290" y="77" width="60" height="91" rx="6" fill="#87949E"/><text x="320" y="231" fill="#526578" font-size="13" text-anchor="middle">AC TRANSFORMER · kVA / VECTOR GROUP</text>""",
        "ac_motor": """<circle cx="320" cy="120" r="91" fill="#DBE2E7" stroke="#778794" stroke-width="6"/><circle cx="320" cy="120" r="62" fill="#AAB8C2" stroke="#6F808D" stroke-width="4"/><circle cx="320" cy="120" r="24" fill="#334B5D"/><path d="M320 29V5 M320 211v27 M229 120h-24 M411 120h24" stroke="#6E7F8B" stroke-width="8"/><path d="M276 76l88 88 M364 76l-88 88" stroke="#8796A0" stroke-width="5"/><text x="320" y="242" fill="#526578" font-size="13" text-anchor="middle">AC MOTOR · STARTING CURRENT</text>""",
        "pump": """<rect x="99" y="89" width="286" height="98" rx="34" fill="#5D869B" stroke="#3E667B" stroke-width="5"/><rect x="352" y="65" width="99" height="147" rx="16" fill="#D9E2E8" stroke="#788995" stroke-width="5"/><circle cx="316" cy="138" r="48" fill="#C4D1D8" stroke="#70828F" stroke-width="5"/><path d="M316 138c29-29 48-8 23 21s-49 10-23-21z" fill="#3C7E99"/><path d="M112 117H62 M445 87h66V54" stroke="#6E8C9A" stroke-width="11"/><text x="320" y="241" fill="#526578" font-size="13" text-anchor="middle">PUMP · FLOW / HEAD / η</text>""",
    })
    drawing_type = component_type
    if component_type == "disconnect_switch" and slot_id == "battery_disconnect":
        drawing_type = "disconnect_switch"
    elif component_type == "disconnect_switch" and slot_id == "pv_disconnect":
        drawing_type = "pv_disconnect"
        drawings["pv_disconnect"] = drawings["disconnect_switch"].replace(
            "BATTERY ISOLATOR · POLES / VOLTAGE / CURRENT", "PV DC ISOLATOR · POLES / VOLTAGE / CURRENT"
        )
    elif component_type == "cable" and slot_id == "ac_cabling":
        drawing_type = "ac_cabling"
    elif component_type == "circuit_breaker":
        if slot_id == "circuit_breaker":
            drawing_type = "ac_circuit_breaker"
        elif slot_id == "battery_main_breaker":
            drawing_type = "dc_circuit_breaker"
    drawing = drawings.get(drawing_type, f"""
      <rect x="140" y="42" width="360" height="160" rx="14" fill="#E6EBEF" stroke="#6E8291" stroke-width="5"/>
      <path d="M175 82h290 M175 112h290 M175 142h290" stroke="#8295A2" stroke-width="7" stroke-linecap="round"/>
      <text x="320" y="230" text-anchor="middle" fill="#526578" font-size="13" font-weight="700">{html.escape(drawing_type.replace('_', ' ').upper())}</text>
    """)
    return (
        '<svg viewBox="0 0 640 250" width="100%" height="100%" '
        'preserveAspectRatio="xMidYMid meet" role="img" '
        'aria-label="Ilustración técnica de la categoría de componente" '
        'xmlns="http://www.w3.org/2000/svg">'
        '<rect x="0" y="0" width="640" height="250" rx="12" fill="#F4F6F8"/>'
        f'{drawing}</svg>'
    )


def _render_component_visual(
    component: dict[str, Any] | None,
    *,
    component_type: str,
    slot_id: str | None = None,
) -> None:
    """Full-width media frame with a local SVG fallback; failed URLs never show broken-image icons."""
    component = component or {}
    image_url = component.get("image_url")
    image_status = str(component.get("image_status") or "").upper()
    # Never overlay an unverified family/reference image over the role-specific drawing.
    # Photos are shown only when the catalog explicitly identifies their provenance as
    # exact-model OEM, user-uploaded, or verified listing media.
    approved_image_statuses = {
        "OEM_EXACT_MPN", "OEM_PRODUCT_IMAGE_EXACT", "USER_UPLOADED", "VERIFIED_EXACT_MPN",
        "OEM_PRODUCT_IMAGE", "OEM_BOARD_FAMILY_IMAGE", "MODEL_LISTING",
        "FAMILY_VARIANT_REFERENCE", "OEM_FAMILY_IMAGE",
    }
    safe_image_url = ""
    if image_status in approved_image_statuses and isinstance(image_url, str) and image_url.startswith("https://"):
        if not any(char in image_url for char in ('"', "'", "\\", "\r", "\n", "(", ")")):
            safe_image_url = html.escape(image_url, quote=True)

    svg = _component_illustration_svg(component_type, slot_id=slot_id)
    photo_layer = (
        '<div class="ese-product-photo" '
        f'style="background-image:url(&quot;{safe_image_url}&quot;)"></div>'
        if safe_image_url else ""
    )
    st.markdown(
        '<div class="ese-product-media-frame">'
        f'<div class="ese-product-illustration">{svg}</div>'
        f'{photo_layer}'
        '</div>',
        unsafe_allow_html=True,
    )

    status = image_status
    status_labels = {
        "OEM_PRODUCT_IMAGE": "Foto OEM externa · referencia MID por confirmar",
        "OEM_BOARD_FAMILY_IMAGE": "Foto OEM de familia · variante por confirmar",
        "MODEL_LISTING": "Foto de catálogo comercial · revisión por confirmar",
        "FAMILY_VARIANT_REFERENCE": "Foto de variante de familia · no es el MPN exacto",
        "REFERENCE_ONLY": "Imagen ilustrativa · no identifica el MPN",
        "EXACT_IMAGE_PENDING": "Ilustración vectorial específica · fotografía exacta del MPN pendiente",
        "CATEGORY_VECTOR_EXACT_MODEL_PHOTO_PENDING": "Ilustración vectorial del modelo · foto exacta del MPN pendiente",
        "CATEGORY_VECTOR_EXACT_MATERIAL": "Ilustración técnica del material · fotografía exacta pendiente",
        "OEM_FAMILY_IMAGE": "Fotografía OEM de familia · sección/variante identificada en ficha",
        "USER_UPLOADED": "Imagen aportada al proyecto",
    }
    if safe_image_url:
        status_label = status_labels.get(status, "Fotografía externa · referencia por verificar")
    elif component:
        status_label = status_labels.get(status, "Ilustración de categoría · imagen pendiente")
    else:
        status_label = "Ilustración de categoría · selecciona un MPN"

    source_url = component.get("image_source_url")
    if isinstance(source_url, str) and source_url.startswith("https://"):
        safe_source = html.escape(source_url, quote=True)
        st.caption(f"{status_label} · [Origen]({safe_source})")
    else:
        st.caption(status_label)


def _component_parameter_summary(
    component: dict[str, Any],
    slot_id: str,
) -> list[tuple[str, Any, str, str]]:
    records = _component_attribute_records(component)
    definitions = {item.get("id"): item for item in get_attributes()}
    priorities = {
        "pv_module": (
            "maximum_power_w", "vmp_v", "imp_a", "voc_v", "isc_a",
            "power_tolerance_pct", "maximum_system_voltage_v",
        ),
        "mppt_controller": (
            "charge_current_max_a", "pv_input_voltage_max_v",
            "system_nominal_voltage_options", "pv_input_power_max_at_12v_w",
            "mppt_voltage_max_v", "mppt_voltage_min_offset_from_battery_v",
            "pv_open_circuit_voltage_max_at_25c_v", "pv_input_power_max_at_24v_w",
        ),
        "battery_bank": (
            "battery_voltage_nominal_v", "battery_voltage_min_v",
            "battery_voltage_max_v", "capacity_ah", "nominal_energy_kwh",
            "discharge_current_max_a", "discharge_current_peak_max_a",
        ),
        "pv_cabling": (
            "conductor_cross_section_mm2", "wire_gauge_awg", "recommended_cable_specification",
            "rated_voltage_v", "conductor_material", "operating_temperature_min_c",
            "operating_temperature_max_c", "cable_length_m", "cable_ampacity_a",
        ),
        "battery_dc_cabling": (
            "conductor_cross_section_mm2", "wire_gauge_awg", "recommended_cable_specification",
            "cable_ampacity_a", "rated_voltage_v", "conductor_material",
            "operating_temperature_min_c", "operating_temperature_max_c", "cable_length_m",
            "insulation_material", "cable_installation_method",
        ),
        "battery_main_fuse": (
            "rated_current_a", "rated_voltage_v", "breaking_capacity_ka",
            "fuse_holder_required", "fuse_holder_model",
        ),
        "battery_main_breaker": (
            "rated_current_a", "pole_count", "trip_curve", "device_current_type", "suitable_for_isolation",
        ),
        "battery_disconnect": (
            "rated_current_a", "pole_count", "peak_current_a", "peak_duration_s", "terminal_stud_diameter_mm",
        ),
        "dc_busbar": ("rated_current_a", "rated_voltage_v", "terminal_count", "conductor_material"),
        "ac_distribution_board": ("module_count", "ingress_protection_ip", "ik_rating"),
        "grounding_conductor": ("conductor_cross_section_mm2", "wire_gauge_awg", "conductor_material", "recommended_cable_specification", "cable_ampacity_a"),
        "ac_cabling": ("conductor_cross_section_mm2", "wire_gauge_awg", "recommended_cable_specification", "rated_voltage_v", "conductor_material", "operating_temperature_max_c", "cable_length_m", "cable_ampacity_a"),
        "terminal_blocks": ("recommended_cable_specification", "wire_gauge_awg", "terminal_stud_diameter_mm"),
        "inverter_main": (
            "inverter_continuous_power_w", "inverter_surge_power_w",
            "inverter_surge_duration_s", "dc_input_voltage_min_v",
            "dc_input_voltage_max_v", "inverter_rated_efficiency_min_pct",
            "inverter_output_thd_max_pct", "inverter_output_frequency_options_hz",
        ),
        "ac_meter": (
            "ac_voltage_v", "rated_current_a", "maximum_direct_current_a",
            "operating_voltage_min_v", "operating_voltage_max_v",
            "measurement_current_min_a", "measurement_starting_current_a",
            "modbus_baud_min_bps",
        ),
        "embedded_devkit": (
            "logic_voltage_v", "operating_temperature_min_c",
            "operating_temperature_max_c",
        ),
        "rs485_mppt": (
            "galvanic_isolation_voltage_v", "logic_voltage_v",
            "communication_protocol",
        ),
        "rs485_ac_meter": (
            "galvanic_isolation_voltage_v", "logic_voltage_v",
            "communication_protocol",
        ),
    }
    output: list[tuple[str, Any, str, str]] = []
    for attribute_id in priorities.get(slot_id, ()):
        record = records.get(attribute_id)
        if not record or record.get("value") is None:
            continue
        definition = definitions.get(attribute_id, {})
        output.append((
            str(definition.get("label") or attribute_id),
            record.get("value"),
            str(record.get("unit") or definition.get("unit") or ""),
            str(record.get("verification_status") or "UNKNOWN"),
        ))
        if len(output) >= 8:
            break
    return output


def _render_design_envelope(
    selected_component_records: dict[str, dict[str, Any]],
    constraints: list[dict[str, Any]],
) -> None:
    """Show only evidenced OEM windows and explicit user/design bounds."""
    definitions = {item.get("id"): item for item in get_attributes()}
    windows: list[dict[str, Any]] = []
    consumed: set[tuple[str, str]] = set()

    for slot_id, component in selected_component_records.items():
        records = _component_attribute_records(component)
        role = next(
            (label for label, _, candidate_slot in _ROLE_SLOTS if candidate_slot == slot_id),
            slot_id,
        )
        for attribute_id, record in records.items():
            if record.get("value") is None:
                continue
            definition = definitions.get(attribute_id, {})
            unit = str(record.get("unit") or definition.get("unit") or "")
            label = str(definition.get("label") or attribute_id)
            value = record.get("value")
            status = str(record.get("verification_status") or "UNKNOWN")
            provenance = record.get("provenance") or {}

            if attribute_id in {
                "maximum_system_voltage_v",
                "maximum_series_fuse_a",
                "maximum_direct_current_a",
            }:
                windows.append({
                    "role": role,
                    "parameter": label,
                    "minimum": None,
                    "maximum": value,
                    "unit": unit,
                    "status": status,
                    "source": provenance.get("source_url") or provenance.get("source") or "Ficha pendiente",
                })
                continue

            if "_min_" in attribute_id:
                maximum_id = attribute_id.replace("_min_", "_max_", 1)
                maximum = records.get(maximum_id)
                if maximum and maximum.get("value") is not None:
                    maximum_unit = str(
                        maximum.get("unit")
                        or definitions.get(maximum_id, {}).get("unit")
                        or ""
                    )
                    if unit.casefold() == maximum_unit.casefold():
                        windows.append({
                            "role": role,
                            "parameter": re.sub(r"\s*(mínimo|máximo).*", "", label, flags=re.I),
                            "minimum": value,
                            "maximum": maximum.get("value"),
                            "unit": unit,
                            "status": (
                                "VERIFIED_FROM_SOURCE"
                                if status == maximum.get("verification_status") == "VERIFIED_FROM_SOURCE"
                                else "UNVERIFIED / MIXED"
                            ),
                            "source": provenance.get("source_url") or provenance.get("source") or "Ficha pendiente",
                        })
                        consumed.add((slot_id, attribute_id))
                        consumed.add((slot_id, maximum_id))
                        continue

            if "_max_" in attribute_id:
                minimum_id = attribute_id.replace("_max_", "_min_", 1)
                if (slot_id, minimum_id) in consumed:
                    continue
                minimum = records.get(minimum_id)
                if minimum and minimum.get("value") is not None:
                    continue
                windows.append({
                    "role": role,
                    "parameter": label,
                    "minimum": None,
                    "maximum": value,
                    "unit": unit,
                    "status": status,
                    "source": provenance.get("source_url") or provenance.get("source") or "Ficha pendiente",
                })
                consumed.add((slot_id, attribute_id))
                continue

            if "_min_" in attribute_id:
                windows.append({
                    "role": role,
                    "parameter": label,
                    "minimum": value,
                    "maximum": None,
                    "unit": unit,
                    "status": status,
                    "source": provenance.get("source_url") or provenance.get("source") or "Ficha pendiente",
                })
                consumed.add((slot_id, attribute_id))

    for constraint in constraints:
        if constraint.get("source") == "BASE_PHYSICAL_DISCRETENESS":
            continue
        variable_id = constraint.get("variable_id")
        definition = definitions.get(variable_id, {})
        operator = constraint.get("operator")
        if operator == "between":
            lower, upper = constraint.get("lower"), constraint.get("upper")
        elif operator in {">=", ">"}:
            lower, upper = constraint.get("value"), None
        elif operator in {"<=", "<"}:
            lower, upper = None, constraint.get("value")
        else:
            continue
        windows.append({
            "role": "Diseño del proyecto",
            "parameter": definition.get("label") or variable_id,
            "minimum": lower,
            "maximum": upper,
            "unit": constraint.get("unit") or definition.get("unit") or "",
            "status": constraint.get("severity") or "HARD",
            "source": constraint.get("source_reference") or "Límite de usuario",
        })

    if not windows:
        st.caption("Sin ventanas numéricas documentadas todavía. No se inventan mínimos ni máximos.")
        return

    columns = st.columns(3)
    for index, item in enumerate(windows):
        lower_exists = item["minimum"] is not None
        upper_exists = item["maximum"] is not None
        lower = "—" if not lower_exists else f"{item['minimum']}"
        upper = "—" if not upper_exists else f"{item['maximum']}"
        unit = html.escape(str(item["unit"] or ""))
        lower_markup = (
            f"<div style='flex:1;min-width:0'>"
            f"<div style='font-size:.65rem;letter-spacing:.08em;opacity:.65'>MÍNIMO</div>"
            f"<div style='font-size:1.12rem;font-weight:700;white-space:nowrap'>"
            f"{html.escape(lower)} <span style='font-size:.75rem;font-weight:500;opacity:.72'>{unit}</span>"
            f"</div></div>"
            if lower_exists else ""
        )
        upper_markup = (
            f"<div style='flex:1;min-width:0;text-align:right'>"
            f"<div style='font-size:.65rem;letter-spacing:.08em;opacity:.65'>MÁXIMO</div>"
            f"<div style='font-size:1.12rem;font-weight:700;white-space:nowrap'>"
            f"{html.escape(upper)} <span style='font-size:.75rem;font-weight:500;opacity:.72'>{unit}</span>"
            f"</div></div>"
            if upper_exists else ""
        )
        connector = (
            "<div style='display:flex;align-items:center;gap:5px;margin:.48rem 0 .25rem'>"
            "<span style='width:7px;height:7px;border-radius:50%;background:var(--primary-color)'></span>"
            "<span style='height:2px;flex:1;background:rgba(128,128,128,.35)'></span>"
            "<span style='width:7px;height:7px;border-radius:50%;background:var(--primary-color)'></span>"
            "</div>"
            if lower_exists and upper_exists else
            "<div style='display:flex;align-items:center;gap:5px;margin:.48rem 0 .25rem'>"
            "<span style='width:7px;height:7px;border-radius:50%;background:var(--primary-color)'></span>"
            "<span style='height:2px;flex:1;background:rgba(128,128,128,.22)'></span>"
            "</div>"
        )
        with columns[index % 3]:
            with st.container(border=True):
                st.caption(item["role"])
                st.markdown(f"**{item['parameter']}**")
                st.markdown(
                    "<div style='display:flex;justify-content:space-between;align-items:flex-end;gap:.75rem'>"
                    f"{lower_markup}{upper_markup}</div>{connector}",
                    unsafe_allow_html=True,
                )
                status = item["status"]
                status_label = {
                    "VERIFIED_FROM_SOURCE": "Fuente documentada",
                    "VERIFIED_FROM_OEM": "OEM verificado",
                    "UNVERIFIED_CANDIDATE": "Candidato · revisión pendiente",
                    "CANDIDATE": "Candidato",
                    "HARD": "Restricción HARD",
                    "SOFT": "Preferencia SOFT",
                }.get(status, status)
                st.caption(status_label)
                source = item.get("source")
                if isinstance(source, str) and source.startswith(("https://", "http://")):
                    st.markdown(f"[Ficha / origen]({source})")
                else:
                    st.caption(str(source))


def render_inverse_design_page() -> None:
    st.header("Diseñador de sistema eléctrico")
    st.caption("Síntesis de potencia · selección OEM por MPN · topología · límites operativos · verificación")

    with st.expander("Guía rápida", expanded=False):
        st.markdown(
            "Selecciona cualquier equipo. Las tarjetas muestran datos disponibles y "
            "ventanas documentadas; busca alternativas desde cada tarjeta. "
            "Los límites no documentados permanecen pendientes."
        )

    components: dict[str, dict[str, Any]] = st.session_state.setdefault("ese_components", {})
    if st.session_state.pop("inverse_reveal_auxiliary_on_next_run", False):
        st.session_state["inverse_show_auxiliary_components"] = True
    if st.session_state.pop("inverse_reveal_supplier_panel_on_next_run", False):
        st.session_state["inverse_supplier_panel_open"] = True

    pending_assignment = st.session_state.pop("inverse_supplier_pending_slot_assignment", None)
    if isinstance(pending_assignment, dict):
        pending_slot = pending_assignment.get("slot_id")
        pending_component = pending_assignment.get("component_id")
        valid_slots = {slot_id for _, _, slot_id in _ROLE_SLOTS}
        if pending_slot in valid_slots and pending_component in components:
            # Set widget state before the corresponding selectbox is instantiated.
            st.session_state[f"inverse-anchor-{pending_slot}"] = pending_component
            if pending_slot not in _CORE_ROLE_SLOT_IDS:
                st.session_state["inverse_show_auxiliary_components"] = True
            st.session_state["inverse_supplier_panel_open"] = True
    reference_col, action_col = st.columns([4, 1.35], vertical_alignment="center")
    with reference_col:
        st.markdown("**Caso de referencia · NG-DEMO-165**")
        st.caption("5 equipos de potencia/medición + 1 carga AC experimental de 100 W")
    with action_col:
        if st.button(
            "Cargar / restaurar",
            type="primary",
            width="stretch",
            key="load-ng-demo-165",
        ):
            try:
                added, existing = _seed_reference_case()
                st.session_state["ese_project"]["name"] = "NG-DEMO-165"
                st.success(f"{added} incorporados · {existing} ya existentes.")
                st.rerun()
            except (OSError, ValueError, KeyError) as exc:
                st.error(f"No se pudo importar la línea base: {exc}")

    components = st.session_state.get("ese_components", {})
    live_selection_preview = _build_live_selection_preview(components)
    excluded_candidate_rows: list[dict[str, Any]] = []
    selected_ids: dict[str, str | None] = {}
    st.subheader("Equipos comerciales del sistema")
    st.caption("Selecciona equipos reales por fabricante y MPN. Los filtros paramétricos se recalculan al cambiar cualquier selección.")
    st.caption(
        "Búsqueda pública sin credenciales: 21.677 registros de módulos FV CEC y "
        "2.343 registros de inversores CEC/SAM. La cobertura pública se ampliará por familia."
    )
    st.checkbox(
        "Exigir conectividad nativa verificada en equipos activos (MPPT, inversor, BMS, medidores y EMS)",
        value=False,
        key="inverse_require_native_connectivity",
        help="Una tarjeta opcional, un gateway externo o una conectividad sin evidencia OEM no satisface este requisito.",
    )

    local_provider_status = provider_status(_supplier_credentials())
    connected_catalogs = [
        item["provider"] for item in local_provider_status
        if item.get("configured") and item["provider"] in {"Mouser", "Nexar / Octopart", "DigiKey"}
    ]
    if components:
        st.caption(
            f"Inventario local: {len(components)} componentes registrados · "
            f"Catálogos API: {', '.join(connected_catalogs) if connected_catalogs else 'sin credenciales conectadas'}"
        )
        if not connected_catalogs:
            st.info(
                "Los desplegables muestran únicamente los MPN ya registrados. "
                "No hay API de Mouser, Nexar o DigiKey conectada para traer más opciones. "
                "Configura sus credenciales en Streamlit → Manage app → Settings → Secrets, "
                "o registra una ficha OEM/distribuidor desde la búsqueda comercial."
            )
        else:
            st.caption(
                "Los MPN externos no aparecen en los desplegables hasta ejecutar una búsqueda "
                "y añadir el candidato al proyecto."
            )

    if not components:
        st.info("Importa NG-DEMO-165 para cargar cinco equipos base y la lámpara experimental de 100 W, o registra otros componentes.")
    else:
        st.subheader("Arquitectura eléctrica · secuencia de potencia")
        st.markdown(
            """
            <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;margin:.2rem 0 .55rem">
              <div style="border:1px solid rgba(128,128,128,.35);border-radius:9px;padding:10px">
                <div style="font-size:.68rem;opacity:.7">01 · GENERACIÓN</div>
                <div style="font-weight:650">Campo FV</div><div style="font-size:.78rem">Módulos y strings</div>
              </div>
              <div style="border:1px solid rgba(128,128,128,.35);border-radius:9px;padding:10px">
                <div style="font-size:.68rem;opacity:.7">02–03 · DC</div>
                <div style="font-weight:650">Protección + BESS</div><div style="font-size:.78rem">MPPT, batería y bus DC</div>
              </div>
              <div style="border:1px solid rgba(128,128,128,.35);border-radius:9px;padding:10px">
                <div style="font-size:.68rem;opacity:.7">04 · AC</div>
                <div style="font-weight:650">Inversor + tablero</div><div style="font-size:.78rem">Protección por ramal y cargas</div>
              </div>
              <div style="border:1px solid rgba(128,128,128,.35);border-radius:9px;padding:10px">
                <div style="font-size:.68rem;opacity:.7">05 · MEDICIÓN</div>
                <div style="font-weight:650">Supervisión</div><div style="font-size:.78rem">Energía y variables de sitio</div>
              </div>
            </div>
            <div style="border-left:3px solid rgba(80,130,175,.8);padding:.48rem .72rem;margin:.2rem 0 .65rem;background:rgba(128,128,128,.07);font-size:.82rem">
              <strong>06 · Red PE paralela:</strong> masas expuestas → bonding → barra PE → conductor PE → sistema de tierra.
              No se representa como un conductor activo en serie.
            </div>
            """,
            unsafe_allow_html=True,
        )
        show_auxiliary_components = st.checkbox(
            "Mostrar todas las etapas y materiales de la instalación",
            value=True,
            key="inverse_show_auxiliary_components",
        )
        active_stage = None
        card_columns = []
        stage_card_index = 0
        for index, (label, component_type, slot_id) in enumerate(_ROLE_SLOTS):
            if slot_id not in _CORE_ROLE_SLOT_IDS and not show_auxiliary_components:
                existing_selection = st.session_state.get(f"inverse-anchor-{slot_id}")
                if existing_selection in components:
                    selected_ids[slot_id] = existing_selection
                continue

            stage = _ROLE_STAGE_BY_SLOT.get(slot_id, "accessories")
            if stage != active_stage:
                stage_title, stage_description = _ROLE_STAGE_LABELS[stage]
                st.divider()
                st.subheader(stage_title)
                st.caption(stage_description)
                card_columns = st.columns(3)
                stage_card_index = 0
                active_stage = stage

            compatible = [
                key for key, item in components.items()
                if item.get("component_type_id") == component_type
                and _component_matches_role(item, component_type=component_type, slot_id=slot_id)
            ]
            if not compatible:
                compatible = [
                    key for key, item in components.items()
                    if str(item.get("category", "")).casefold() == component_type.casefold()
                    and _component_matches_role(item, component_type=component_type, slot_id=slot_id)
                ]

            family_label = _SLOT_SUPPLIER_FAMILY.get(slot_id, "")
            live_constraints = _auto_supplier_constraints(
                family_label, live_selection_preview
            )
            candidate_evaluations = {
                key: evaluate_component_candidate(components[key], live_constraints)
                for key in compatible
            } if live_constraints else {}
            excluded_for_slot = [
                key for key, evaluation in candidate_evaluations.items()
                if evaluation.get("status") == "CANDIDATE_FAIL"
            ]
            current_component = st.session_state.get(f"inverse-anchor-{slot_id}")
            visible_compatible = [
                key for key in compatible
                if not live_constraints
                or candidate_evaluations[key].get("status") != "CANDIDATE_FAIL"
            ]
            current_is_incompatible = current_component in excluded_for_slot
            if current_is_incompatible and current_component not in visible_compatible:
                visible_compatible.append(current_component)

            with card_columns[stage_card_index % 3]:
                with st.container(border=True):
                    _render_component_visual(
                        components.get(current_component),
                        component_type=component_type,
                        slot_id=slot_id,
                    )
                    st.markdown(f"**{label}**")

                    def _format_local_component(value: str | None) -> str:
                        if value is None:
                            return "— Quitar selección —"
                        status = candidate_evaluations.get(value, {}).get("status")
                        selection_status = str(components[value].get("selection_status") or "")
                        prefix = {
                            "CANDIDATE_PASS": "✓ Filtro preliminar",
                            "HOLD": "◷ Datos pendientes",
                            "CANDIDATE_FAIL": "✕ Incompatible",
                        }.get(status, "")
                        if not prefix and selection_status in {"SELECTED_HOLD", "CANDIDATE_HOLD"}:
                            prefix = "◷ Preselección documental · HOLD"
                        elif not prefix and selection_status == "CANDIDATE":
                            prefix = "◇ Candidato por verificar"
                        name = _component_label(components[value])
                        return f"{prefix} · {name}" if prefix else name

                    options: list[str | None] = [None] + visible_compatible
                    selected = st.selectbox(
                        "Fabricante / modelo",
                        options,
                        format_func=_format_local_component,
                        key=f"inverse-anchor-{slot_id}",
                    )
                    selected_ids[slot_id] = selected
                    st.caption(
                        f"{len(visible_compatible)} modelo(s) en el inventario local de este rol. "
                        "Las alternativas externas se añaden después de incorporarlas al proyecto."
                    )

                    if selected:
                        selected_component = components[selected]
                        st.caption(
                            f"{selected_component.get('manufacturer') or 'Fabricante pendiente'}"
                            f" · {selected_component.get('model') or 'MPN pendiente'}"
                        )
                        if selected_component.get("product_code"):
                            st.caption(f"MPN / código: {selected_component['product_code']}")
                        st.caption(_component_connectivity_summary(selected_component))
                        if slot_id in {"pv_cabling", "battery_dc_cabling", "ac_cabling", "grounding_conductor"}:
                            cable_records = _component_attribute_records(selected_component)
                            cable_definitions = {item.get("id"): item for item in get_attributes()}
                            cable_ids = (
                                "conductor_cross_section_mm2", "wire_gauge_awg", "conductor_material",
                                "recommended_cable_specification", "rated_voltage_v",
                                "operating_temperature_max_c", "cable_length_m", "cable_ampacity_a",
                                "insulation_material", "cable_installation_method",
                            )
                            cable_rows = []
                            for attribute_id in cable_ids:
                                record = cable_records.get(attribute_id)
                                if not record or record.get("value") is None:
                                    continue
                                definition = cable_definitions.get(attribute_id, {})
                                cable_rows.append({
                                    "Parámetro": definition.get("label") or attribute_id,
                                    "Valor": record.get("value"),
                                    "Unidad": record.get("unit") or definition.get("unit") or "—",
                                    "Evidencia": record.get("verification_status") or "UNKNOWN",
                                })
                            if cable_rows:
                                st.dataframe(build_streamlit_dataframe(cable_rows), width="stretch", hide_index=True)
                            required_cable_fields = ("conductor_cross_section_mm2", "conductor_material", "cable_length_m")
                            missing_cable_fields = [field for field in required_cable_fields if not cable_records.get(field)]
                            if missing_cable_fields:
                                st.warning("Cable incompleto · HOLD. Falta: " + ", ".join(missing_cable_fields) + ". La sección nominal del MPN no sustituye ampacidad corregida, caída, cortocircuito y coordinación.")
                            else:
                                st.caption("La sección comercial está identificada; la liberación sigue condicionada a ampacidad corregida, caída, cortocircuito, método de instalación y protección.")
                        parameter_summary = _component_parameter_summary(
                            selected_component, slot_id
                        )
                        if parameter_summary:
                            chips = " · ".join(
                                (
                                    f"{name}: **{value} {unit}** "
                                    f"· {'fuente' if status == 'VERIFIED_FROM_SOURCE' else 'OEM' if status == 'VERIFIED_FROM_OEM' else 'candidato' if status == 'UNVERIFIED_CANDIDATE' else 'revisar'}"
                                )
                                for name, value, unit, status in parameter_summary[:3]
                            )
                            st.markdown(chips)
                            if len(parameter_summary) > 3:
                                with st.expander("Más parámetros de ficha", expanded=False):
                                    st.dataframe(
                                        build_streamlit_dataframe([
                                            {
                                                "Parámetro": name,
                                                "Valor": value,
                                                "Unidad": unit,
                                                "Estado": status,
                                            }
                                            for name, value, unit, status in parameter_summary[3:]
                                        ]),
                                        width="stretch",
                                        hide_index=True,
                                    )
                        else:
                            st.caption("Parámetros de ficha pendientes.")

                        quantity_by_slot = st.session_state.setdefault(
                            "inverse_component_quantities", {}
                        )
                        current_quantity = int(
                            quantity_by_slot.get(
                                slot_id,
                                selected_component.get("quantity", 1),
                            ) or 1
                        )
                        quantity_by_slot[slot_id] = st.number_input(
                            "Unidades físicas",
                            min_value=1,
                            max_value=1000,
                            value=current_quantity,
                            step=1,
                            key=f"inverse-quantity-{slot_id}",
                        )
                        if current_is_incompatible and selected == current_component:
                            st.error("La selección actual incumple una restricción derivada.")
                        if candidate_evaluations.get(selected, {}).get("status") == "HOLD":
                            st.caption("HOLD · falta evidencia para afirmar compatibilidad.")
                    else:
                        st.caption("Selecciona un modelo registrado o busca uno comercial.")
                        empty_context = _ROLE_EMPTY_CONTEXT.get(slot_id)
                        if empty_context:
                            level, message = empty_context
                            if level == "warning":
                                st.warning(message)
                            else:
                                st.info(message)

                    if live_constraints:
                        pass_count = sum(
                            item.get("status") == "CANDIDATE_PASS"
                            for item in candidate_evaluations.values()
                        )
                        hold_count = sum(
                            item.get("status") == "HOLD"
                            for item in candidate_evaluations.values()
                        )
                        st.caption(f"{pass_count} filtros preliminares · {hold_count} en HOLD")

                    public_library_id = {
                        "pv_module": "cec_pv_modules",
                        "inverter": "cec_inverters",
                    }.get(component_type)
                    if public_library_id:
                        _render_public_catalog_search(slot_id, public_library_id)

                    with st.expander("Buscar otras marcas / MPN", expanded=False):
                        external_directory = _ENF_PUBLIC_DIRECTORY_BY_COMPONENT.get(component_type)
                        if external_directory:
                            st.markdown(
                                f"[{external_directory[1]}]({external_directory[0]})"
                            )
                            st.caption(
                                "Directorio público navegable. Para importar el modelo, "
                                "confirma el MPN exacto y añade su ficha técnica al proyecto."
                            )
                        search_text = st.text_input(
                            "Buscar por descripción / característica",
                            placeholder="Modelo o parámetro",
                            key=f"inverse-slot-query-{slot_id}",
                        )
                        exact_mpn = st.text_input(
                            "MPN exacto (opcional)",
                            placeholder="Código del fabricante",
                            key=f"inverse-slot-mpn-{slot_id}",
                        )
                        if st.button(
                            "Consultar catálogos externos",
                            key=f"inverse-slot-search-{slot_id}",
                            width="stretch",
                        ):
                            st.session_state["inverse_supplier_family"] = family_label
                            st.session_state["inverse_supplier_query"] = search_text
                            st.session_state["inverse_supplier_mpn"] = exact_mpn
                            st.session_state["inverse_supplier_trigger_search"] = True
                            st.session_state["inverse_supplier_active_slot"] = slot_id
                            st.session_state["inverse_reveal_auxiliary_on_next_run"] = (
                                slot_id not in _CORE_ROLE_SLOT_IDS
                            )
                            st.session_state["inverse_reveal_supplier_panel_on_next_run"] = True
                            st.rerun()

            stage_card_index += 1
            if excluded_for_slot:
                excluded_rows = [
                    {
                        "Rol": label,
                        "Fabricante": components[key].get("manufacturer"),
                        "Modelo": components[key].get("model"),
                        "Estado": "CANDIDATE_FAIL",
                        "Diagnóstico": "; ".join(
                            check.get("reason", "")
                            for check in candidate_evaluations[key].get("checks", [])
                            if check.get("status") == "CANDIDATE_FAIL"
                        ),
                    }
                    for key in excluded_for_slot
                ]
                excluded_candidate_rows.extend(excluded_rows)

    if excluded_candidate_rows:
        with st.expander(
            "Candidatos locales excluidos por incompatibilidad paramétrica demostrada",
            expanded=False,
        ):
            st.dataframe(
                pd.DataFrame(excluded_candidate_rows),
                width="stretch",
                hide_index=True,
            )
    if live_selection_preview.get("preview_conflicts"):
        st.warning("Datos en conflicto · filtros en pausa.")
        with st.expander("Ver conflictos", expanded=False):
            st.dataframe(
                pd.DataFrame(live_selection_preview["preview_conflicts"]),
                width="stretch",
                hide_index=True,
            )

    selected_components = {
        slot_id: component_id
        for slot_id, component_id in selected_ids.items()
        if component_id
    }

    anchor_signature = tuple(sorted(
        (slot, component_id, int(st.session_state.get("inverse_component_quantities", {}).get(
            slot, components[component_id].get("quantity", 1)
        )))
        for slot, component_id in selected_components.items()
    ))
    if st.session_state.get("inverse_anchor_signature") != anchor_signature:
        st.session_state["inverse_anchor_signature"] = anchor_signature
        st.session_state.pop("inverse_design_result", None)
        st.session_state["inverse_discrete_choices"] = {}
        st.session_state.pop("inverse_supplier_results", None)
        st.session_state.pop("inverse_supplier_query_used", None)

    selected_component_records = {
        slot: {
            **components[component_id],
            "quantity": int(st.session_state.get("inverse_component_quantities", {}).get(
                slot, components[component_id].get("quantity", 1)
            )),
        }
        for slot, component_id in selected_components.items()
    }
    _render_native_connectivity_summary(
        selected_component_records,
        required=bool(st.session_state.get("inverse_require_native_connectivity", False)),
    )
    topology_constraints, topology_review_gates = derive_selected_component_constraints(selected_component_records)
    user_design_constraints = _render_design_constraints()
    active_design_constraints = (
        base_design_constraints()
        + topology_constraints
        + user_design_constraints
    )
    with st.expander("Topología · serie / paralelo", expanded=bool(selected_component_records)):
        topology_user_values = _render_topology_factor_selectors(
            selected_component_records,
            active_design_constraints,
        )

    with st.expander("Rangos de operación y límites documentados", expanded=True):
        _render_design_envelope(
            selected_component_records,
            active_design_constraints,
        )

    component_values, component_conflicts = _selected_component_values(components, selected_components)
    manual_values = _manual_values()
    known_values, manual_conflicts = merge_design_inputs(component_values, manual_values)
    topology_seed_values = derive_selected_topology_values(selected_component_records)
    known_values, topology_conflicts = merge_design_inputs(known_values, topology_seed_values)
    known_values, topology_choice_conflicts = merge_design_inputs(known_values, topology_user_values)
    conflicts = component_conflicts + manual_conflicts + topology_conflicts + topology_choice_conflicts

    input_signature = tuple(sorted(
        (
            variable_id,
            str(record.get("value")),
            str(record.get("unit")),
            str(record.get("verification_status")),
        )
        for variable_id, record in known_values.items()
    ))
    constraint_signature = json.dumps(active_design_constraints, sort_keys=True, ensure_ascii=False, default=str)
    input_signature = (input_signature, constraint_signature)
    if st.session_state.get("inverse_input_signature") != input_signature:
        st.session_state["inverse_input_signature"] = input_signature
        st.session_state.pop("inverse_design_result", None)
        st.session_state.pop("inverse_design_preview", None)
        st.session_state["inverse_discrete_choices"] = {}

    if conflicts:
        st.error(f"{len(conflicts)} conflicto(s) de datos · síntesis bloqueada.")
        with st.expander("Ver conflictos y resolver", expanded=True):
            st.dataframe(pd.DataFrame(conflicts), width="stretch", hide_index=True)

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
                st.session_state["inverse_discrete_choices"] = {}
                st.rerun()

    with st.expander("Condiciones del sitio, cargas y objetivos", expanded=False):
        _add_manual_value()

    with st.expander(f"Entradas conocidas y procedencia · {len(known_values)}", expanded=False):
        if known_values:
            labels = _variable_labels()
            rows = []
            for variable_id, record in known_values.items():
                rows.append({
                    "Variable": labels.get(variable_id, variable_id),
                    "Valor": record.get("value"),
                    "Unidad": record.get("unit") or "—",
                    "Estado": record.get("verification_status", "UNKNOWN"),
                    "Origen": record.get("component") or record.get("provenance", {}).get("source") or record.get("record_type") or "Sin referencia",
                })
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        else:
            st.caption("Sin datos técnicos cargados.")

    with st.expander("Despejes inversos · avanzado", expanded=False):
        inverse_choices = _render_equation_choices(known_values)
    if "inverse_choices" not in locals():
        inverse_choices = {}
    choice_signature = tuple(sorted(inverse_choices.items()))
    if st.session_state.get("inverse_choice_signature") != choice_signature:
        st.session_state["inverse_choice_signature"] = choice_signature
        st.session_state.pop("inverse_design_result", None)
        st.session_state["inverse_discrete_choices"] = {}

    preview_result = None
    if not conflicts:
        preview_result = run_inverse_design(
            known_values,
            inverse_choices,
            discrete_choices=st.session_state.get("inverse_discrete_choices", {}),
        )
        preview_result = _attach_engineering_validation(
            preview_result,
            constraints=active_design_constraints,
            selected_components=selected_component_records,
            review_gates=topology_review_gates,
        )
        st.session_state["inverse_design_preview"] = preview_result

    if st.button("Calcular y verificar sistema", type="primary", width="stretch"):
        if conflicts:
            st.error("Síntesis bloqueada · resuelve los conflictos de datos.")
        else:
            result = run_inverse_design(
                known_values,
                inverse_choices,
                discrete_choices=st.session_state.get("inverse_discrete_choices", {}),
            )
            result = _attach_engineering_validation(
                result,
                constraints=active_design_constraints,
                selected_components=selected_component_records,
                review_gates=topology_review_gates,
            )
            st.session_state["inverse_design_result"] = result
            st.rerun()

    result = st.session_state.get("inverse_design_result")
    if result:
        st.divider()
        st.subheader("Resultado de ingeniería")
        st.markdown(f"**{result.get('engineering_status', 'HOLD')}** · Estado global")
        report = result.get("design_constraints", {})
        totals = result.get("topology_totals", {})
        pv_col, battery_col, inverter_col = st.columns(3)
        pv_col.metric(
            "Campo FV",
            totals.get("pv_module_total_count") if totals.get("pv_module_total_count") is not None else "Por determinar",
            help="Cantidad de módulos FV instalada.",
        )
        battery_col.metric(
            "Banco BESS",
            totals.get("battery_module_total_count") if totals.get("battery_module_total_count") is not None else "Por determinar",
            help="Cantidad de unidades de batería instaladas.",
        )
        inverter_col.metric(
            "Restricciones HARD",
            f"{report.get('hard_failures', 0)} FAIL / {report.get('hard_holds', 0)} HOLD",
        )
        if result.get("design_constraints", {}).get("results"):
            with st.expander("Límites HARD / SOFT · detalle", expanded=False):
                st.dataframe(pd.DataFrame(report["results"]), width="stretch", hide_index=True)
        quantity_results = result.get("component_quantity_validation", {}).get("results", [])
        if quantity_results:
            with st.expander("Cantidad comercial · conciliación serie/paralelo", expanded=False):
                st.dataframe(pd.DataFrame(quantity_results), width="stretch", hide_index=True)
        review_results = result.get("oem_topology_review", [])
        if review_results:
            with st.expander("Verificaciones OEM pendientes", expanded=False):
                st.dataframe(pd.DataFrame(review_results), width="stretch", hide_index=True)
        counts = {
            status: sum(item.get("status") == status for item in result["equations"])
            for status in ("PASS", "CANDIDATE", "FAIL", "HOLD")
        }
        cols = st.columns(4)
        for col, status in zip(cols, ("PASS", "CANDIDATE", "FAIL", "HOLD")):
            col.metric(status, counts[status])
        st.caption(
            f"{result['equation_count']} ecuaciones · "
            f"{len(result['calculated_variables'])} variables calculadas"
        )

        discrete_equations = [
            item for item in result["equations"]
            if item.get("integer_candidates")
        ]
        if discrete_equations:
            next_discrete_choices = dict(st.session_state.get("inverse_discrete_choices", {}))
            with st.expander(
                f"Configuración de cantidades enteras · {len(discrete_equations)} opciones",
                expanded=bool(result.get("pending_discrete_choices")),
            ):
                if result.get("pending_discrete_choices"):
                    st.warning("Hay cantidades enteras por decidir; no se aceptan strings fraccionarios.")
                with st.form("inverse-discrete-choice-form"):
                    for equation in discrete_equations:
                        equation_id = equation["equation_id"]
                        candidates = [int(value) for value in equation["integer_candidates"]]
                        options = ["Sin seleccionar"] + candidates
                        current_choice = next_discrete_choices.get(equation_id)
                        default_index = options.index(current_choice) if current_choice in options else 0
                        selected_integer = st.selectbox(
                            f"{equation_id} · {equation.get('solve_for')}",
                            options,
                            index=default_index,
                            key=f"inverse-discrete-{equation_id}",
                        )
                        if selected_integer == "Sin seleccionar":
                            next_discrete_choices.pop(equation_id, None)
                        else:
                            next_discrete_choices[equation_id] = int(selected_integer)
                    apply_discrete = st.form_submit_button(
                        "Aplicar cantidades enteras y recalcular diseño",
                        type="primary",
                    )
                if apply_discrete:
                    st.session_state["inverse_discrete_choices"] = next_discrete_choices
                    updated_result = run_inverse_design(
                        known_values,
                        inverse_choices,
                        discrete_choices=next_discrete_choices,
                    )
                    updated_result = _attach_engineering_validation(
                        updated_result,
                        constraints=active_design_constraints,
                        selected_components=selected_component_records,
                        review_gates=topology_review_gates,
                    )
                    st.session_state["inverse_design_result"] = updated_result
                    st.rerun()

        with st.expander("Trazabilidad · variables, ecuaciones y requisitos", expanded=False):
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
                st.dataframe(pd.DataFrame(derived_rows), width="stretch", hide_index=True)
    
            requirement_rows = build_component_requirements(result)
            if requirement_rows:
                st.markdown("**Siguientes requisitos de selección**")
                st.dataframe(pd.DataFrame(requirement_rows), width="stretch", hide_index=True)
    
            equation_rows = []
            for item in result["equations"]:
                equation_rows.append({
                    "Ecuación": item.get("equation_id"),
                    "Nombre": item.get("title"),
                    "Estado": item.get("status"),
                    "Salida": item.get("output"),
                    "Valor": item.get("value"),
                    "Variable despejada": item.get("solve_for"),
                    "Alternativas enteras": ", ".join(str(value) for value in item.get("integer_candidates", [])),
                    "Entero seleccionado": item.get("selected_integer_value"),
                    "Datos faltantes": ", ".join(item.get("missing", [])),
                    "Diagnóstico": item.get("reason", ""),
                })
            st.dataframe(pd.DataFrame(equation_rows), width="stretch", hide_index=True)
            st.download_button(
                "Exportar resultado de ingeniería inversa JSON",
                json.dumps(result, ensure_ascii=False, indent=2),
                "ng-demo-165-inverse-design-result.json",
                "application/json",
            )
    
    if st.checkbox(
        "Búsqueda comercial · Mouser / Nexar / DigiKey",
        key="inverse_supplier_panel_open",
        help="Carga Mouser, Nexar y DigiKey solo cuando necesitas consultar alternativas comerciales.",
    ):
        _render_supplier_search(result or preview_result)

    # Controlled-bench equipment approval register is independent of live site/design variables.
    project_state = st.session_state.get("ese_project", {})
    approval_register = project_state.get("engineering_approval_register", {})
    if (
        approval_register
        and project_state.get("engineering_approval_status")
        == "ENGINEERING_APPROVED_FOR_CONTROLLED_BENCH_TEST"
    ):
        with st.expander(
            f"Equipos eléctricos aprobados · {approval_register.get('approval_id', 'NG-DEMO-165')} · Rev. {approval_register.get('revision', '—')}",
            expanded=True,
        ):
            st.success(
                f"{len(approval_register.get('approved_assets', []))} activos aprobados "
                "para el banco experimental de referencia."
            )
            st.caption(approval_register.get("scope", "Alcance de aprobación no documentado."))
            try:
                with _BASELINE_PATH.open("r", encoding="utf-8") as stream:
                    approval_baseline = json.load(stream)
                approved_ids = set(approval_register.get("approved_assets", []))
                approval_rows = [
                    {
                        "ID": asset.get("asset_id"),
                        "Disciplina": asset.get("category"),
                        "Fabricante": asset.get("manufacturer"),
                        "MPN / modelo": asset.get("model"),
                        "Código": asset.get("product_code") or "—",
                        "Cant.": asset.get("quantity", 1),
                        "Aprobación": asset.get("engineering_approval_status", "NO REGISTRADA"),
                        "Adquisición": asset.get("procurement_status", "Por confirmar"),
                    }
                    for asset in approval_baseline.get("selected_assets", [])
                    if asset.get("asset_id") in approved_ids
                ]
                st.dataframe(
                    pd.DataFrame(approval_rows),
                    width="stretch",
                    hide_index=True,
                )
                held_rows = approval_baseline.get("held_assets", [])
                if held_rows:
                    st.caption(
                        "Fuera de la BOM aprobada: "
                        + "; ".join(
                            f"{item.get('asset_id')} ({item.get('model')})"
                            for item in held_rows
                        )
                    )
            except (OSError, json.JSONDecodeError):
                st.warning("No se pudo leer el registro de equipos aprobado desde la línea base.")

    # Engineering readiness is a core design output, not a subpanel of commercial search.
    readiness_source = result or preview_result or {}
    readiness = readiness_source.get("engineering_readiness", {})
    if readiness:
        review = readiness.get("checks", [])
        summary = readiness.get("counts", {})
        with st.expander(
            f"Revisión multidisciplinaria de ingeniería · {summary.get('TOTAL', len(review))} verificaciones",
            expanded=True,
        ):
            st.markdown(f"**Liberación del diseño: {readiness.get('overall_status', 'HOLD')}**")
            st.caption(readiness.get("policy", "Las comprobaciones pendientes no constituyen autorización de construcción."))
            status_cols = st.columns(4)
            for column, status in zip(status_cols, ("PASS", "WARNING", "HOLD", "FAIL")):
                column.metric(status, summary.get(status, 0))
            if readiness.get("domain_summary"):
                st.markdown("**Estado por disciplina**")
                st.dataframe(
                    pd.DataFrame(readiness["domain_summary"]),
                    width="stretch",
                    hide_index=True,
                )
            if review:
                st.markdown("**Registro de verificaciones y acciones de cierre**")
                review_rows = [
                    {
                        "ID": item.get("check_id"),
                        "Disciplina": item.get("domain"),
                        "Verificación": item.get("title"),
                        "Estado": item.get("status"),
                        "Severidad": item.get("severity"),
                        "Diagnóstico": item.get("message"),
                        "Evidencia / acción requerida": item.get("required_evidence"),
                        "Referencia": item.get("reference"),
                    }
                    for item in review
                ]
                st.dataframe(
                    pd.DataFrame(review_rows),
                    width="stretch",
                    hide_index=True,
                )
            if not readiness.get("release_allowed", False):
                st.error(
                    "No liberar para construcción, compra definitiva ni puesta en servicio: "
                    "existen FAIL/HOLD y/o advertencias de ingeniería por resolver."
                )
            else:
                st.success(
                    "Las verificaciones registradas están cerradas; todavía se requieren revisión profesional, "
                    "inspección y aceptación del proyecto."
                )

    with st.expander("Elementos pendientes / HOLD"):
        held_assets = st.session_state.get("inverse_held_assets", [])
        external_queue = st.session_state.get("inverse_external_queue", [])
        if held_assets:
            st.markdown("**Activos excluidos / en HOLD**")
            st.dataframe(pd.DataFrame(held_assets), width="stretch", hide_index=True)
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
                width="stretch",
                hide_index=True,
            )

    with st.expander("Biblioteca de ecuaciones y modelos físicos", expanded=False):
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
        st.dataframe(pd.DataFrame(formula_rows), width="stretch", hide_index=True)
        st.markdown("**Modelos físicos**")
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
        st.dataframe(pd.DataFrame(model_rows), width="stretch", hide_index=True)
