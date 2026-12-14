"""Deterministic, auditable material sequence for low-voltage PV+BESS systems."""
from __future__ import annotations

from typing import Any, Mapping, Sequence


ELECTRICAL_MATERIAL_STAGES: tuple[dict[str, Any], ...] = (
    {
        "sequence": 1, "stage_id": "PV_GENERATION",
        "title": "Generación fotovoltaica",
        "flow": "Módulo(s) → strings → cable FV → conectores",
        "purpose": "Definir Ns/Np y la envolvente de tensión, corriente y potencia del generador.",
        "materials": (
            {"slot_id": "pv_module", "component_type_id": "pv_module", "material": "Módulo fotovoltaico",
             "requirement": "REQUIRED", "applicability": "Un módulo o conjunto FV forma el generador.",
             "equation_ids": ("EQ-PV-003", "EQ-PV-004", "EQ-PV-005", "EQ-PV-006", "EQ-PV-007", "EQ-PV-008"),
             "study_ids": (), "design_outputs": ("Ns/Np", "Voc fría", "Vmp caliente", "Isc del arreglo", "potencia DC")},
            {"slot_id": "pv_cabling", "component_type_id": "cable", "material": "Cable FV DC",
             "requirement": "REQUIRED", "applicability": "Cada circuito FV necesita conductores definidos por recorrido e instalación.",
             "equation_ids": ("EQ-CABLE-001", "EQ-CABLE-003", "EQ-CABLE-004", "EQ-PV-008"),
             "study_ids": ("ES-PROT-001", "ES-PROT-002", "ES-PROT-003"),
             "design_outputs": ("sección", "ampacidad corregida", "caída de tensión", "soportabilidad térmica")},
            {"slot_id": "power_connectors", "component_type_id": "connector", "material": "Conectores FV compatibles",
             "requirement": "REQUIRED", "applicability": "En cada interfaz módulo–cable–equipo; las mitades deben tener compatibilidad OEM documentada.",
             "equation_ids": ("EQ-PV-004", "EQ-PV-008"), "study_ids": (),
             "design_outputs": ("tensión/corriente asignadas", "sección aceptada", "compatibilidad de pareja", "IP")},
        ),
        "gate_ids": ("PV-STRING-TOPOLOGY", "PV-COLD-VOC", "PV-HOT-VMP", "PV-ARRAY-ISC", "PV-MODULE-LIMITS"),
    },
    {
        "sequence": 2, "stage_id": "PV_DC_PROTECTION_AND_MPPT",
        "title": "Circuito FV DC, protección y MPPT",
        "flow": "Strings → protección aplicable → seccionamiento → MPPT",
        "purpose": "Coordinar el circuito FV con corriente inversa, aislamiento, límites de entrada y sobretensiones.",
        "materials": (
            {"slot_id": "pv_string_fuse", "component_type_id": "dc_fuse", "material": "Fusible gPV de string",
             "requirement": "CONDITIONAL", "applicability": "Se determina con strings en paralelo, corriente inversa, límite del módulo y norma aplicable.",
             "equation_ids": ("EQ-PV-005", "EQ-PV-008"), "study_ids": ("ES-PROT-002", "ES-PROT-003"),
             "design_outputs": ("aplicabilidad", "In", "Un DC", "poder de corte", "curva e I²t")},
            {"slot_id": "pv_combiner", "component_type_id": "combiner_box", "material": "Caja combinadora FV",
             "requirement": "CONDITIONAL", "applicability": "Depende de cantidad de strings y de la arquitectura de protección/maniobra.",
             "equation_ids": ("EQ-PV-005", "EQ-PV-008"), "study_ids": ("ES-PROT-002", "ES-PROT-003"),
             "design_outputs": ("entradas/salidas", "corriente agregada", "protección por string", "IP")},
            {"slot_id": "pv_disconnect", "component_type_id": "disconnect_switch", "material": "Seccionador FV DC",
             "requirement": "REQUIRED", "applicability": "Aislamiento/maniobra de la rama FV; rating DC/PV, categoría, polos y esquema definidos para la topología real.",
             "equation_ids": ("EQ-PV-004", "EQ-PV-008"), "study_ids": ("ES-PROT-008",),
             "design_outputs": ("Ue", "Ie", "categoría", "polos", "capacidad de aislamiento")},
            {"slot_id": "surge_protection_dc", "component_type_id": "spd", "material": "SPD FV DC",
             "requirement": "CONDITIONAL", "applicability": "Se decide por evaluación de riesgo, recorrido, exposición y coordinación de aislamiento.",
             "equation_ids": ("EQ-PV-004",), "study_ids": ("ES-PROT-006",),
             "design_outputs": ("Ucpv/Uc", "Up efectivo", "Iscpv", "tipo/ubicación", "respaldo")},
            {"slot_id": "mppt_controller", "component_type_id": "mppt_controller", "material": "Controlador MPPT",
             "requirement": "REQUIRED", "applicability": "Debe aceptar simultáneamente la envolvente FV, batería y corriente de carga.",
             "equation_ids": ("EQ-PV-004", "EQ-PV-005", "EQ-PV-007", "EQ-MPPT-001", "EQ-MPPT-002"),
             "study_ids": (), "design_outputs": ("Voc máx.", "ventana MPPT", "Isc FV admisible", "corriente de carga")},
        ),
        "gate_ids": ("PV-REVERSE-CURRENT", "PV-ISOLATOR-RATING", "MPPT-ISC-LIMIT", "MPPT-VOLTAGE-WINDOW", "SPD-RISK-COORDINATION"),
    },
    {
        "sequence": 3, "stage_id": "BESS_DC",
        "title": "Almacenamiento y distribución DC",
        "flow": "Batería/BMS → fusible → seccionador → barra DC → ramal inversor",
        "purpose": "Coordinar corriente continua/transitoria, cortocircuito, BMS, caída de tensión y límites dinámicos.",
        "materials": (
            {"slot_id": "battery_bank", "component_type_id": "battery", "material": "Banco de baterías / BESS",
             "requirement": "REQUIRED", "applicability": "Arquitectura serie/paralelo y límites compatibles con MPPT e inversor.",
             "equation_ids": ("EQ-BAT-001", "EQ-BAT-002", "EQ-BAT-003", "EQ-BAT-004"),
             "study_ids": ("ES-BESS-005", "ES-BESS-006"),
             "design_outputs": ("kWh nominales/utilizables", "DoD/SOH", "ventana V", "corrientes y energía de falla")},
            {"slot_id": "external_bms", "component_type_id": "bms", "material": "BMS externo",
             "requirement": "CONDITIONAL", "applicability": "Solo si la batería no incorpora un BMS adecuado o el diseño exige una unidad externa.",
             "equation_ids": ("EQ-MPPT-002", "EQ-INV-003"), "study_ids": ("ES-BESS-006",),
             "design_outputs": ("límites charge/discharge", "corriente/tiempo de pico", "protecciones")},
            {"slot_id": "battery_main_fuse", "component_type_id": "dc_fuse", "material": "Fusible principal DC de batería",
             "requirement": "REQUIRED", "applicability": "OBLIGATORIO según EPEVER: fusible rápido en el lado de batería, distancia máxima 150 mm. Rating, curva y poder de corte se coordinan con Ik prospectiva, BMS, conductor y equipos; el MPN queda HOLD.",
             "equation_ids": ("EQ-INV-001", "EQ-INV-002", "EQ-CABLE-003", "EQ-CABLE-004"),
             "study_ids": ("ES-PROT-001", "ES-PROT-002", "ES-PROT-003"),
             "design_outputs": ("In", "tensión DC", "poder de corte", "curvas", "I²t", "coordinación BMS")},
            {"slot_id": "battery_main_breaker", "component_type_id": "circuit_breaker", "material": "Interruptor automático DC principal 2P",
             "requirement": "REQUIRED", "applicability": "La tabla EPEVER para IP500-12-Plus indica DC/2P–63 A como referencia; validar tensión, corriente de falla, curva y cable reales antes de liberarlo.",
             "equation_ids": ("EQ-INV-001", "EQ-INV-002", "EQ-CABLE-003", "EQ-CABLE-004"),
             "study_ids": ("ES-PROT-001", "ES-PROT-002", "ES-PROT-003"),
             "design_outputs": ("In/Un DC", "polos", "curva", "Icu/Ics a la tensión efectiva", "selectividad y tiempo")},
            {"slot_id": "battery_disconnect", "component_type_id": "disconnect_switch", "material": "Seccionador de batería DC",
             "requirement": "REQUIRED", "applicability": "Aislamiento del banco; no sustituye al fusible salvo conjunto certificado para ambas funciones.",
             "equation_ids": ("EQ-INV-001", "EQ-MPPT-001"), "study_ids": ("ES-PROT-009",),
             "design_outputs": ("corriente máxima de rama", "Ue DC", "categoría", "polos", "servicio")},
            {"slot_id": "dc_busbar", "component_type_id": "busbar", "material": "Barra colectora DC",
             "requirement": "REQUIRED", "applicability": "Se define por arquitectura de ramas, corrientes simultáneas, temperatura y capacidad de cortocircuito.",
             "equation_ids": ("EQ-INV-001", "EQ-MPPT-001", "EQ-CABLE-002"), "study_ids": ("ES-PROT-001", "ES-PROT-003"),
             "design_outputs": ("corriente agregada", "Ik/I²t", "temperatura", "bornes")},
            {"slot_id": "battery_dc_cabling", "component_type_id": "cable", "material": "Cable batería–barra/inversor DC",
             "requirement": "REQUIRED", "applicability": "Cada tramo se calcula según longitud, corriente, terminales, instalación y protección.",
             "equation_ids": ("EQ-CABLE-001", "EQ-CABLE-003", "EQ-CABLE-004", "EQ-INV-001", "EQ-INV-002"),
             "study_ids": ("ES-PROT-001", "ES-PROT-002", "ES-PROT-003"),
             "design_outputs": ("sección", "caída", "ampacidad", "soportabilidad", "terminales")},
        ),
        "gate_ids": ("BESS-ENERGY-ENVELOPE", "BESS-BMS-CHARGE", "BESS-INVERTER-CONTINUOUS", "BESS-INVERTER-SURGE", "BESS-FAULT-LEVEL", "BESS-CABLE-DROP"),
    },
    {
        "sequence": 4, "stage_id": "AC_DISTRIBUTION",
        "title": "Conversión DC/AC y distribución de cargas",
        "flow": "Inversor → tablero → protección por circuito → cables → cargas",
        "purpose": "Definir demanda, corriente, capacidad de falla, protecciones, caída de tensión y arranques.",
        "materials": (
            {"slot_id": "inverter_main", "component_type_id": "inverter", "material": "Inversor DC/AC",
             "requirement": "REQUIRED", "applicability": "Compatibilidad DC con BESS y salida AC con cada carga y esquema de protección.",
             "equation_ids": ("EQ-INV-001", "EQ-INV-002", "EQ-INV-003", "EQ-AC-001"), "study_ids": (),
             "design_outputs": ("P continua", "surge/duración", "V/f/fases", "neutro/tierra", "corriente de falla limitada")},
            {"slot_id": "ac_distribution_board", "component_type_id": "distribution_board", "material": "Tablero de distribución AC",
             "requirement": "REQUIRED", "applicability": "Dimensionado por circuitos, protecciones, disipación, envolvente y mantenibilidad.",
             "equation_ids": ("EQ-AC-001", "EQ-CABLE-003"), "study_ids": ("ES-PROT-002", "ES-PROT-003"),
             "design_outputs": ("In conjunto", "cortocircuito", "disipación", "IP", "espacios")},
            {"slot_id": "circuit_breaker", "component_type_id": "circuit_breaker", "material": "Interruptor automático por circuito",
             "requirement": "REQUIRED", "applicability": "Protección coordinada con carga, conductor, falla mínima/máxima y fuente limitada.",
             "equation_ids": ("EQ-AC-001", "EQ-CABLE-003", "EQ-CABLE-004"),
             "study_ids": ("ES-PROT-001", "ES-PROT-002", "ES-PROT-003", "ES-PROT-007"),
             "design_outputs": ("In/curva", "Icu/Ics/Icn", "tiempo", "selectividad")},
            {"slot_id": "residual_current_protection", "component_type_id": "rcd", "material": "Protección diferencial/residual",
             "requirement": "CONDITIONAL", "applicability": "Tipo y esquema dependen de fuente, neutro/tierra, manual OEM, cargas y norma.",
             "equation_ids": (), "study_ids": ("ES-PROT-004", "ES-PROT-005", "ES-EARTH-001"),
             "design_outputs": ("tipo", "IΔn", "In", "tiempo", "compatibilidad inversor")},
            {"slot_id": "surge_protection_ac", "component_type_id": "spd", "material": "SPD AC",
             "requirement": "CONDITIONAL", "applicability": "Evaluación de riesgo, categoría de sobretensión, Uw, esquema de tierra y ubicación.",
             "equation_ids": (), "study_ids": ("ES-PROT-006",),
             "design_outputs": ("Uc", "Up efectivo", "tipo/ubicación", "respaldo")},
            {"slot_id": "ac_cabling", "component_type_id": "cable", "material": "Cableado de salida AC",
             "requirement": "REQUIRED", "applicability": "Un registro por circuito/ramal; no agrupar toda la salida en una sola sección.",
             "equation_ids": ("EQ-CABLE-005", "EQ-CABLE-006", "EQ-CABLE-003", "EQ-CABLE-004", "EQ-AC-001"),
             "study_ids": ("ES-PROT-001", "ES-PROT-002", "ES-PROT-003", "ES-PROT-007"),
             "design_outputs": ("sección", "ampacidad", "ΔV", "Ik", "protección")},
            {"slot_id": "electrical_load", "component_type_id": "electrical_load", "material": "Carga(s) AC/DC",
             "requirement": "REQUIRED", "applicability": "Sin inventario/perfil de carga no se cierra potencia de inversor, autonomía ni ramales.",
             "equation_ids": ("EQ-AC-001", "EQ-BAT-004"), "study_ids": ("ES-MOTOR-001", "ES-BESS-005"),
             "design_outputs": ("P/Q/S", "FP", "perfil", "arranque", "energía no servida")},
            {"slot_id": "ac_motor", "component_type_id": "ac_motor", "material": "Motor eléctrico AC (si existe)",
             "requirement": "CONDITIONAL", "applicability": "Solo si el inventario de cargas contiene motores.",
             "equation_ids": ("EQ-AC-001", "EQ-LOAD-001"), "study_ids": ("ES-MOTOR-001",),
             "design_outputs": ("In", "Ia", "duración", "FP arranque", "surge")},
            {"slot_id": "pump", "component_type_id": "pump", "material": "Bomba (si existe)",
             "requirement": "CONDITIONAL", "applicability": "Solo si hay demanda hidráulica y curva de operación definida.",
             "equation_ids": ("EQ-LOAD-001",), "study_ids": ("ES-MOTOR-001",),
             "design_outputs": ("Q/H", "potencia mecánica", "η", "arranque")},
            {"slot_id": "transformer", "component_type_id": "transformer", "material": "Transformador AC (si aplica)",
             "requirement": "CONDITIONAL", "applicability": "Solo cuando las tensiones, el aislamiento o la topología de salida AC requieran transformación.",
             "equation_ids": ("EQ-AC-001", "EQ-CONV-001"), "study_ids": (),
             "design_outputs": ("relación", "potencia", "impedancia", "grupo/vectorial", "aislamiento")},
        ),
        "gate_ids": ("AC-LOAD-INVENTORY", "AC-INVERTER-INTERFACE", "AC-FAULT-LEVEL", "AC-BRANCH-PROTECTION", "AC-VOLTAGE-DROP", "AC-EARTHING-COMPATIBILITY"),
    },
    {
        "sequence": 5, "stage_id": "MEASUREMENT_AND_CONTROL",
        "title": "Medición, supervisión y control energético",
        "flow": "Fronteras de medida AC/DC → variables de sitio → supervisión",
        "purpose": "Definir variables necesarias sin introducir diseño de PCB ni arquitectura embebida.",
        "materials": (
            {"slot_id": "ac_meter", "component_type_id": "ac_meter", "material": "Medidor de energía AC", "requirement": "PROJECT_DEPENDENT",
             "applicability": "Según frontera de medida y validación energética.", "equation_ids": ("EQ-AC-001",), "study_ids": (),
             "design_outputs": ("V/I/P/Q/E", "rango", "clase", "frontera")},
            {"slot_id": "dc_meter", "component_type_id": "dc_meter", "material": "Medidor de energía DC", "requirement": "OPTIONAL",
             "applicability": "Cuando el balance energético DC lo requiera.", "equation_ids": ("EQ-CABLE-002",), "study_ids": (),
             "design_outputs": ("V/I/P/E DC", "rango", "precisión")},
            {"slot_id": "current_transformer", "component_type_id": "current_transformer", "material": "Transformador de corriente", "requirement": "CONDITIONAL",
             "applicability": "Solo si el rango o arquitectura del medidor necesita TC externo.", "equation_ids": ("EQ-AC-001",), "study_ids": (),
             "design_outputs": ("relación", "burden", "clase", "saturación")},
            {"slot_id": "irradiance_sensor", "component_type_id": "irradiance_sensor", "material": "Sensor de irradiancia POA", "requirement": "OPTIONAL",
             "applicability": "Para medir/validar recurso FV y rendimiento.", "equation_ids": ("EQ-PV-002", "EQ-PV-006"), "study_ids": (),
             "design_outputs": ("rango", "precisión", "orientación", "calibración")},
            {"slot_id": "temperature_sensor", "component_type_id": "temperature_sensor", "material": "Sensor de temperatura", "requirement": "OPTIONAL",
             "applicability": "Para validar temperatura de célula/módulo o ambiente.", "equation_ids": ("EQ-PV-002", "EQ-PV-003", "EQ-PV-007"), "study_ids": (),
             "design_outputs": ("rango", "precisión", "ubicación", "calibración")},
            {"slot_id": "energy_controller", "component_type_id": "energy_controller", "material": "EMS/controlador de energía", "requirement": "OPTIONAL",
             "applicability": "Se define después de cerrar requisitos de operación del sistema eléctrico.", "equation_ids": ("EQ-MPPT-001", "EQ-BAT-004"), "study_ids": ("ES-BESS-005",),
             "design_outputs": ("consignas", "límites", "interfaces", "fallback")},
            {"slot_id": "industrial_iot_gateway", "component_type_id": "industrial_iot_gateway", "material": "Pasarela industrial (si se requiere)",
             "requirement": "OPTIONAL", "applicability": "Solo cuando la arquitectura de operación requiera una pasarela comercial externa; no forma parte de la ruta de potencia.",
             "equation_ids": (), "study_ids": (), "design_outputs": ("interfaces", "protocolos", "alimentación", "envolvente")},
        ),
        "gate_ids": ("MEASUREMENT-BOUNDARIES", "SENSOR-ACCURACY", "METER-RATINGS"),
    },
    {
        "sequence": 6, "stage_id": "PROTECTIVE_EARTH",
        "title": "Red PE, puesta a tierra y equipotencialidad",
        "flow": "Masas expuestas → bonding → barra PE → conductor PE → electrodo/sistema de tierra",
        "purpose": "Red de protección paralela a los conductores activos; PE no es neutro ni negativo DC.",
        "materials": (
            {"slot_id": "protective_earth_bar", "component_type_id": "protective_earth_bar", "material": "Barra de protección PE", "requirement": "REQUIRED",
             "applicability": "Interconecta los conductores PE de la instalación.", "equation_ids": (),
             "study_ids": ("ES-PROT-001", "ES-EARTH-001"),
             "design_outputs": ("corriente de falla", "capacidad térmica", "terminales")},
            {"slot_id": "grounding_conductor", "component_type_id": "grounding_conductor", "material": "Conductor de protección PE", "requirement": "REQUIRED",
             "applicability": "Se dimensiona por esquema, corriente/tiempo de falla, material, protección mecánica y norma.", "equation_ids": ("EQ-CABLE-004",),
             "study_ids": ("ES-PROT-001", "ES-PROT-004", "ES-PROT-005", "ES-EARTH-001"),
             "design_outputs": ("S_PE", "continuidad", "impedancia del lazo")},
            {"slot_id": "protective_bonding_kit", "component_type_id": "protective_bonding_kit", "material": "Uniones equipotenciales", "requirement": "REQUIRED",
             "applicability": "Une las masas y partes conductoras simultáneamente accesibles según la instalación.", "equation_ids": ("EQ-CABLE-004",),
             "study_ids": ("ES-PROT-001", "ES-EARTH-001"),
             "design_outputs": ("sección", "continuidad", "compatibilidad de materiales")},
            {"slot_id": "earth_electrode", "component_type_id": "earth_electrode", "material": "Electrodo de puesta a tierra", "requirement": "CONDITIONAL",
             "applicability": "Tipo/número dependen del esquema y del suelo; RA se verifica mediante medición, no por ficha geométrica.", "equation_ids": (),
             "study_ids": ("ES-PROT-004", "ES-PROT-005", "ES-EARTH-001"),
             "design_outputs": ("tipo/material", "resistividad del suelo", "RA medida", "método de ensayo")},
        ),
        "gate_ids": ("EARTHING-SCHEME", "PE-SECTION", "PE-CONTINUITY", "EARTH-ELECTRODE-RA", "AUTO-DISCONNECTION", "INVERTER-NEUTRAL-TOPOLOGY"),
    },
    {
        "sequence": 7, "stage_id": "TERMINATIONS_AND_ENCLOSURE",
        "title": "Terminales, distribución física y montaje",
        "flow": "Conductor/equipo → terminal → envolvente → identificación/mantenimiento",
        "purpose": "Cerrar compatibilidad mecánica, eléctrica y térmica de cada interfaz.",
        "materials": (
            {"slot_id": "terminal_blocks", "component_type_id": "terminal_block", "material": "Borneras y terminales", "requirement": "REQUIRED",
             "applicability": "En cada unión; rating y par de apriete según ficha OEM.", "equation_ids": (), "study_ids": ("ES-PROT-002",),
             "design_outputs": ("sección/material", "In/Un", "par", "temperatura")},
        ),
        "gate_ids": ("TERMINAL-COMPATIBILITY", "ENCLOSURE-IP", "THERMAL-RISE", "LABELING-AND-SERVICE"),
    },
)


def _component_status(component: Mapping[str, Any] | None) -> tuple[str, str]:
    if not component:
        return "NOT_SELECTED", "Sin MPN seleccionado."
    manufacturer = str(component.get("manufacturer") or "Fabricante pendiente")
    model = str(component.get("model") or "MPN pendiente")
    status = str(component.get("oem_verification_status") or component.get("verification_status") or "").upper()
    if status in {"VERIFIED_FROM_OEM", "OEM_VERIFIED"}:
        return "SELECTED_OEM_VERIFIED", f"{manufacturer} · {model}; evidencia OEM registrada."
    return "SELECTED_HOLD", f"{manufacturer} · {model}; selección no equivale a compatibilidad liberada."


def build_material_sequence_matrix(
    *,
    selected_components: Mapping[str, Mapping[str, Any]] | None = None,
    formulas: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build a material matrix; never promote an MPN selection to design PASS."""
    selected_components = selected_components or {}
    formula_map = {str(item.get("id")): item for item in (formulas or ())}
    stages = []
    rows = []
    counts = {"REQUIRED": 0, "CONDITIONAL": 0, "PROJECT_DEPENDENT": 0, "OPTIONAL": 0,
              "NOT_SELECTED": 0, "SELECTED_HOLD": 0, "SELECTED_OEM_VERIFIED": 0}
    for stage in ELECTRICAL_MATERIAL_STAGES:
        stage_rows = []
        for material in stage["materials"]:
            state, selection_text = _component_status(selected_components.get(material["slot_id"]))
            requirement = str(material["requirement"])
            counts[requirement] = counts.get(requirement, 0) + 1
            counts[state] = counts.get(state, 0) + 1
            equation_titles = [
                f"{formula_id} · {formula_map[formula_id].get('title', '')}"
                if formula_id in formula_map else formula_id
                for formula_id in material.get("equation_ids", ())
            ]
            row = {
                "Etapa": stage["title"], "Material": material["material"],
                "Rol": material["slot_id"], "Tipo": material["component_type_id"],
                "Aplicabilidad": requirement, "Criterio": material["applicability"],
                "Selección": selection_text, "Estado de selección": state,
                "Ecuaciones": "; ".join(equation_titles) or "Sin ecuación directa asociada",
                "Estudios": "; ".join(material.get("study_ids", ())) or "—",
                "Salidas de ingeniería": "; ".join(material.get("design_outputs", ())),
            }
            rows.append(row)
            stage_rows.append(row)
        stages.append({
            "sequence": stage["sequence"], "stage_id": stage["stage_id"], "title": stage["title"],
            "flow": stage["flow"], "purpose": stage["purpose"], "gate_ids": list(stage["gate_ids"]),
            "materials": stage_rows,
        })
    return {
        "schema_version": "ese-electrical-material-sequence-v1",
        "scope": "Deterministic low-voltage PV+BESS electrical design; probabilistic optimization and embedded hardware are outside this scope.",
        "stages": stages, "rows": rows, "counts": counts, "selection_is_not_release": True,
    }
