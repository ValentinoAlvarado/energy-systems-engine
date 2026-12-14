from __future__ import annotations

from collections import Counter
from typing import Any


_VERIFIED_STATES = {
    "VERIFIED_FROM_OEM",
    "VERIFIED_FROM_SOURCE",
    "VERIFIED_EXPERIMENTALLY",
    "VERIFIED_NORMATIVE_SOURCE",
    "MEASURED",
}
_STATUS_ORDER = {"PASS": 0, "WARNING": 1, "HOLD": 2, "FAIL": 3}


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed == parsed and abs(parsed) != float("inf") else None


def _record(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    return {"value": value}


def _component_attribute(component: dict[str, Any], attribute_id: str) -> dict[str, Any]:
    attributes = component.get("attributes") or []
    if isinstance(attributes, dict):
        return _record(attributes.get(attribute_id))
    if isinstance(attributes, list):
        for item in attributes:
            if not isinstance(item, dict):
                continue
            key = item.get("attribute_id") or item.get("name") or item.get("id")
            if str(key or "") == attribute_id:
                return item
    return {}


def _lookup(
    variable_id: str,
    values: dict[str, Any],
    components: dict[str, dict[str, Any]],
    component_types: set[str] | None = None,
) -> dict[str, Any]:
    direct = _record(values.get(variable_id))
    direct_status = str(direct.get("verification_status") or "").upper()
    if variable_id in values and (
        direct.get("value") is not None or direct_status in {"CONFLICT", "FAILED_VALIDATION"}
    ):
        # A conflict is authoritative evidence of ambiguity; do not hide it by
        # falling back to a component attribute with an apparently valid value.
        return direct
    for component in components.values():
        if component_types and component.get("component_type_id") not in component_types:
            continue
        found = _component_attribute(component, variable_id)
        if found.get("value") is not None:
            return found
    return direct


def _first_component(
    components: dict[str, dict[str, Any]],
    *component_types: str,
) -> dict[str, Any] | None:
    for component in components.values():
        if component.get("component_type_id") in component_types:
            return component
    return None


def _pv_array_nameplate_power(
    selected_components: dict[str, dict[str, Any]],
    values: dict[str, Any],
) -> tuple[float | None, bool, str]:
    """Compute STC nameplate array power from one selected module MPN and explicit Ns/Np."""
    direct = _lookup("pv_array_nameplate_power_w", values, selected_components, {"pv_module"})
    if direct.get("value") is not None:
        value = _number(direct.get("value"))
        return value, _verified(direct), "explicit pv_array_nameplate_power_w scenario value"
    modules = [
        item for item in selected_components.values()
        if item.get("component_type_id") == "pv_module"
    ]
    if len(modules) != 1:
        return None, False, "Select one uniform PV module MPN before calculating Ns×Np×Pmax."
    module_power = _component_attribute(modules[0], "maximum_power_w")
    ns_record = _lookup("series_module_count", values, selected_components)
    np_record = _lookup("parallel_string_count", values, selected_components)
    ns = _number(ns_record.get("value"))
    np = _number(np_record.get("value"))
    pmax = _number(module_power.get("value"))
    if (
        pmax is None or pmax <= 0
        or ns is None or np is None
        or not ns.is_integer() or not np.is_integer()
        or ns < 1 or np < 1
    ):
        return None, False, "Requires a verified module Pmax and explicit positive integer Ns and Np."
    evidence_ok = _verified(module_power)
    return pmax * int(ns) * int(np), evidence_ok, (
        f"Calculated from Pmax={pmax:g} W, Ns={int(ns)}, Np={int(np)}."
    )


def _aggregate_ac_load_power(
    selected_components: dict[str, dict[str, Any]],
    values: dict[str, Any],
) -> dict[str, Any]:
    """Resolve coincident AC demand from an explicit scenario value or selected loads.

    The engine never assumes a fixed 2 kW (or any other default). If no explicit
    scenario demand is supplied, selected load ratings are summed conservatively,
    multiplied by their physical quantities. This is a steady-state screen; motor
    starting events are checked separately.
    """
    direct = _record(values.get("ac_load_power_w"))
    direct_status = str(direct.get("verification_status") or "").upper()
    if "ac_load_power_w" in values and direct_status in {"CONFLICT", "FAILED_VALIDATION"}:
        return {
            "value": None,
            "unit": direct.get("unit") or "W",
            "verification_status": direct_status,
            "source": "PROJECT_SCENARIO_INPUT",
            "load_count": None,
            "missing": ["Resolve the conflicted or failed explicit AC demand before aggregation."],
            "provenance": direct.get("provenance") or {},
        }
    if (
        "ac_load_power_w" in values
        and direct.get("value") is not None
        and not direct.get("component_id")
        and not direct.get("component")
    ):
        return {
            "value": direct.get("value"),
            "unit": direct.get("unit") or "W",
            "verification_status": direct.get("verification_status") or "USER_DECLARED",
            "source": "PROJECT_SCENARIO_INPUT",
            "load_count": None,
            "assumption": "Explicit coincident demand supplied for this operating scenario.",
        }

    loads: list[dict[str, Any]] = []
    seen: set[str] = set()
    missing: list[str] = []
    total = 0.0
    for key, component in selected_components.items():
        if component.get("component_type_id") not in {"electrical_load", "ac_motor", "pump"}:
            continue
        identity = str(component.get("component_id") or key)
        if identity in seen:
            continue
        seen.add(identity)
        raw_power = None
        attribute_name = None
        for candidate in ("rated_power_w", "continuous_ac_power_w", "motor_rated_power_w"):
            record = _component_attribute(component, candidate)
            if record.get("value") is not None:
                raw_power = record
                attribute_name = candidate
                break
        quantity = _number(component.get("quantity", 1))
        power = _number(raw_power.get("value")) if raw_power else None
        if power is None or power < 0 or quantity is None or not quantity.is_integer() or quantity < 1:
            missing.append(str(component.get("model") or identity))
            continue
        contribution = power * int(quantity)
        total += contribution
        loads.append({
            "component_id": identity,
            "model": str(component.get("model") or identity),
            "attribute": attribute_name,
            "unit_power_w": power,
            "quantity": int(quantity),
            "coincident_power_w": contribution,
            "verification_status": str(raw_power.get("verification_status") or "UNKNOWN"),
            "provenance": raw_power.get("provenance") or {},
        })

    if missing:
        return {
            "value": None,
            "unit": "W",
            "verification_status": "INCOMPLETE_LOAD_SET",
            "source": "SELECTED_LOAD_COMPONENTS",
            "load_count": len(loads) + len(missing),
            "missing": missing,
            "loads": loads,
            "assumption": "Cannot total the selected load set while one or more selected loads lack a valid rated power or quantity.",
        }
    if loads:
        return {
            "value": total,
            "unit": "W",
            "verification_status": "AGGREGATED_LOAD_RATINGS",
            "source": "SELECTED_LOAD_COMPONENTS",
            "load_count": len(loads),
            "loads": loads,
            "assumption": "Conservative coincident sum of selected steady-state load ratings; use an explicit scenario demand for a different operating profile. Starting events are evaluated separately.",
        }
    return {
        "value": None,
        "unit": "W",
        "verification_status": "MISSING",
        "source": "NONE",
        "load_count": 0,
        "missing": ["ac_load_power_w or at least one selected AC load with rated_power_w"],
    }


def _verified(record: dict[str, Any]) -> bool:
    status = str(record.get("verification_status") or "").upper()
    provenance = record.get("provenance") or {}
    if status not in _VERIFIED_STATES or not isinstance(provenance, dict):
        return False
    source = (
        provenance.get("source_url")
        or provenance.get("url")
        or provenance.get("source")
        or provenance.get("document")
    )
    location = (
        provenance.get("source_location")
        or provenance.get("page")
        or provenance.get("clause_or_table")
    )
    return bool(source and location and provenance.get("reviewed_by_engineering") is True)


def _equation_status(equations: list[dict[str, Any]], equation_id: str) -> str:
    for equation in equations:
        if equation.get("equation_id") == equation_id:
            status = str(equation.get("status") or "HOLD").upper()
            return status if status in {"PASS", "WARNING", "HOLD", "FAIL"} else "HOLD"
    return "HOLD"


def evaluate_system_engineering_readiness(
    *,
    selected_components: dict[str, dict[str, Any]],
    values: dict[str, Any],
    equations: list[dict[str, Any]] | None = None,
    quantity_checks: list[dict[str, Any]] | None = None,
    topology_review: list[dict[str, Any]] | None = None,
    country: str | None = None,
    study_results: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a conservative, multi-discipline design-release review.

    PASS is reserved for checks with complete, reviewed evidence. Missing design
    inputs or unreviewed source values remain HOLD. This report is not a substitute
    for a licensed engineer's calculations, inspection, or statutory approval.
    """
    equations = equations or []
    quantity_checks = quantity_checks or []
    topology_review = topology_review or []
    study_results = study_results or {}
    checks: list[dict[str, Any]] = []

    def add(
        check_id: str,
        domain: str,
        title: str,
        status: str,
        message: str,
        *,
        severity: str = "MAJOR",
        required_evidence: str = "",
        reference: str = "",
        scope: str = "RELEASE_GATE",
    ) -> None:
        checks.append({
            "check_id": check_id,
            "domain": domain,
            "title": title,
            "status": status,
            "severity": severity,
            "message": message,
            "required_evidence": required_evidence,
            "reference": reference,
            "scope": scope,
            "release_blocking": status in {"FAIL", "HOLD"},
        })

    pv = _first_component(selected_components, "pv_module")
    mppt = _first_component(selected_components, "mppt_controller")
    battery = _first_component(selected_components, "battery", "battery_rack")
    inverter = _first_component(selected_components, "inverter", "hybrid_inverter")
    ac_meter = _first_component(selected_components, "ac_meter")

    # 1. The three topologies are independent engineering decisions.
    add(
        "ARCH-TOPOLOGY-INDEPENDENCE",
        "Arquitectura",
        "Independencia entre campo FV, almacenamiento e inversores",
        "PASS",
        "El número de strings FV no determina el número de inversores. Cada subsistema se dimensiona con sus propias restricciones y después se verifica la interfaz eléctrica.",
        severity="CRITICAL",
        reference="IEC 62548-1:2023+AMD1:2025; alcance de diseño de arrays FV y PCE.",
        scope="ARCHITECTURAL_INVARIANT",
    )

    # 2. Inverter topology is not a generic Ns x Np array.
    if inverter is None:
        add(
            "INV-TOPOLOGY-MISSING",
            "Conversión DC/AC",
            "Arquitectura de conversión",
            "HOLD",
            "No hay un inversor seleccionado; no se puede validar la topología de salida AC.",
            required_evidence="Inversor exacto, MPN, variante, tensión DC, tensión/frecuencia AC y arquitectura admitida.",
        )
    else:
        quantity = _number(inverter.get("quantity", 1))
        series = _number(_lookup("inverter_units_series_count", values, selected_components).get("value"))
        parallel = _number(_lookup("inverter_units_parallel_count", values, selected_components).get("value"))
        total = _number(_lookup("inverter_total_unit_count", values, selected_components).get("value"))
        model = str(inverter.get("model") or "")
        manufacturer = str(inverter.get("manufacturer") or "")
        is_ip500 = manufacturer.casefold() == "epever" and model.casefold() == "ip500-12-plus"
        if quantity is None or not quantity.is_integer() or quantity < 1:
            add(
                "INV-TOPOLOGY-QUANTITY",
                "Conversión DC/AC",
                "Cantidad física de inversores",
                "FAIL",
                "La cantidad comercial de inversores debe ser un entero positivo.",
                severity="CRITICAL",
            )
        elif series is None or parallel is None or total is None:
            add(
                "INV-TOPOLOGY-UNRESOLVED",
                "Conversión DC/AC",
                "Disposición de unidades de inversor",
                "HOLD",
                "La cantidad física está registrada, pero no está resuelta la disposición de las unidades.",
                required_evidence="Diagrama unifilar AC/DC y topología expresamente autorizada por el fabricante.",
            )
        elif not series.is_integer() or not parallel.is_integer() or not total.is_integer():
            add(
                "INV-TOPOLOGY-INTEGER",
                "Conversión DC/AC",
                "Integridad discreta de la topología del inversor",
                "FAIL",
                "Las cantidades físicas de inversores son discretas; no admiten valores fraccionarios.",
                severity="CRITICAL",
            )
        elif int(total) != int(quantity) or int(series * parallel) != int(quantity):
            add(
                "INV-TOPOLOGY-CONSISTENCY",
                "Conversión DC/AC",
                "Conciliación de unidades del inversor",
                "FAIL",
                "La cantidad comercial no coincide con la disposición declarada.",
                severity="CRITICAL",
            )
        elif is_ip500 and (int(series) != 1 or int(parallel) != 1 or int(quantity) != 1):
            add(
                "INV-IPOWER-PLUS-STANDALONE",
                "Conversión DC/AC",
                "Prohibición OEM de conexión múltiple del IPower-Plus",
                "FAIL",
                "El EPEVER IP500-12-Plus seleccionado debe operar como unidad independiente; el fabricante prohíbe conexiones múltiples en serie o paralelo.",
                severity="CRITICAL",
                required_evidence="No aplica para ampliar el número: seleccionar otra arquitectura/equipo cuya operación múltiple esté documentada.",
                reference="EPEVER IPower-Plus User Manual V3.4, safety instructions, página impresa 2.",
            )
        elif int(series) > 1:
            add(
                "INV-SERIES-OEM-PERMISSION",
                "Conversión DC/AC",
                "Autorización OEM de inversores en serie",
                "HOLD",
                "No se presume que las salidas de inversores puedan conectarse en serie. La continuidad de tensión, sincronismo, aislamiento y protección requiere aprobación explícita del modelo.",
                required_evidence="Manual OEM exacto, diagrama de conexión, límites de unidades y condiciones de sincronización/aislamiento.",
            )
        elif int(parallel) > 1:
            permissions = inverter.get("topology_permissions") or {}
            permission = permissions.get("parallel", {}) if isinstance(permissions, dict) else {}
            maximum_units = _number(permission.get("maximum_units")) if isinstance(permission, dict) else None
            supported = (
                isinstance(permission, dict)
                and permission.get("supported") is True
                and bool(permission.get("source_reference"))
                and bool(permission.get("source_revision"))
                and bool(permission.get("source_location"))
                and bool(permission.get("evidence_text"))
                and permission.get("reviewed_by_engineering") is True
                and maximum_units is not None
                and maximum_units.is_integer()
                and maximum_units >= 1
                and parallel.is_integer()
                and parallel <= maximum_units
            )
            add(
                "INV-PARALLEL-OEM-PERMISSION",
                "Conversión DC/AC",
                "Autorización OEM de inversores en paralelo",
                "PASS" if supported else "HOLD",
                "La conexión en paralelo está documentada para esta variante y dentro del número máximo autorizado."
                if supported else
                "La igualdad de unidades está conciliada, pero no demuestra que el inversor admita paralelo, sincronización, reparto de carga ni número múltiple.",
                required_evidence="Autorización OEM de la variante exacta: sincronización, reparto de carga, cableado, máximo de unidades, firmware y protecciones.",
                reference=str(permission.get("source_reference") or ""),
            )
        else:
            add(
                "INV-SINGLE-STANDALONE",
                "Conversión DC/AC",
                "Operación de una unidad independiente",
                "PASS",
                "Una unidad física se configura como un inversor independiente. Esta decisión no depende del número de strings FV.",
                severity="CRITICAL",
            )

    # Carry forward failed or unresolved arithmetic checks without treating them as OEM approval.
    for item in quantity_checks:
        status = str(item.get("status") or "HOLD").upper()
        if status not in {"FAIL", "HOLD"}:
            continue
        component_label = str(item.get("component") or item.get("model") or "Componente")
        add(
            "BOM-" + str(len(checks) + 1).zfill(3),
            "Topología y BOM",
            "Conciliación de cantidad comercial — " + component_label,
            status,
            str(item.get("message") or "La cantidad comercial/topológica requiere resolución."),
            severity="CRITICAL" if status == "FAIL" else "MAJOR",
            required_evidence="Cantidad física, Ns × Np y selección BOM consistentes.",
        )

    # 3. PV string operating envelope and MPPT input interface.
    for equation_id, title, evidence in (
        ("EQ-PV-004", "Voc de string en condición fría", "Voc OEM, coeficiente beta-Voc, temperatura mínima de célula y Ns."),
        ("EQ-PV-007", "Vmp de string en condición caliente", "Vmp OEM, coeficiente beta-Vmp, temperatura máxima de célula y ventana MPPT."),
        ("EQ-PV-005", "Corriente Isc de campo FV", "Isc OEM, coeficiente térmico, temperatura máxima y Np."),
    ):
        status = _equation_status(equations, equation_id)
        add(
            "PV-" + equation_id,
            "Generador FV",
            title,
            status,
            "La ecuación está resuelta y satisface sus verificaciones."
            if status == "PASS" else
            "La comprobación no puede cerrarse con los parámetros y evidencias actuales.",
            severity="CRITICAL",
            required_evidence=evidence,
        )

    cold_voc = _lookup("string_voc_cold_v", values, selected_components, {"pv_module"})
    mppt_vmax = _lookup("pv_input_voltage_max_v", values, selected_components, {"mppt_controller"})
    if cold_voc.get("value") is None or mppt_vmax.get("value") is None:
        add(
            "PV-MPPT-ABSOLUTE-VOLTAGE",
            "Interfaz FV–MPPT",
            "Voc fría frente a tensión absoluta máxima del MPPT",
            "HOLD",
            "Falta Voc fría calculada o el límite absoluto de entrada del MPPT exacto.",
            severity="CRITICAL",
            required_evidence="Voc fría calculada con beta-Voc y Tmin; límite absoluto de entrada DC del MPN/revisión exactos.",
        )
    else:
        v_cold = _number(cold_voc.get("value"))
        v_limit = _number(mppt_vmax.get("value"))
        if v_cold is None or v_limit is None:
            status = "HOLD"
            message = "Uno de los límites no es numérico o finito."
        elif v_cold > v_limit:
            status = "FAIL" if _verified(cold_voc) and _verified(mppt_vmax) else "HOLD"
            message = "La Voc fría candidata excede el máximo del MPPT." if status == "FAIL" else "La comparación sugiere exceso de tensión, pero falta revisión de la evidencia."
        else:
            status = "PASS" if _verified(cold_voc) and _verified(mppt_vmax) else "HOLD"
            message = "Voc fría dentro del límite con evidencia revisada." if status == "PASS" else "La comparación numérica está dentro del límite declarado, pero las fuentes aún no están revisadas por ingeniería."
        add(
            "PV-MPPT-ABSOLUTE-VOLTAGE",
            "Interfaz FV–MPPT",
            "Voc fría frente a tensión absoluta máxima del MPPT",
            status,
            message,
            severity="CRITICAL",
            required_evidence="Revisión de Voc fría, coeficiente térmico, temperatura de diseño y rating DC absoluto.",
        )

    if mppt is None:
        add(
            "MPPT-MISSING",
            "Conversión FV–DC",
            "Controlador de carga MPPT",
            "HOLD",
            "No hay controlador MPPT seleccionado para evaluar la interfaz FV–batería.",
            severity="CRITICAL",
        )
    else:
        mppt_attrs = _component_attribute(mppt, "pv_input_current_max_a")
        if mppt_attrs.get("value") is None:
            mppt_attrs = _component_attribute(mppt, "pv_short_circuit_current_max_a")
        array_isc = _lookup("array_isc_a", values, selected_components, {"pv_module"})
        if mppt_attrs.get("value") is None or array_isc.get("value") is None:
            isc_status = "HOLD"
            isc_message = "Falta la Isc del arreglo corregida por Np/temperatura o el límite de corriente de entrada FV del MPPT."
        else:
            isc_value = _number(array_isc.get("value"))
            isc_limit = _number(mppt_attrs.get("value"))
            if isc_value is None or isc_limit is None:
                isc_status = "HOLD"
                isc_message = "La Isc del arreglo o el límite de entrada FV no es numérico."
            elif isc_value > isc_limit:
                isc_status = "FAIL" if _verified(mppt_attrs) else "HOLD"
                isc_message = "La Isc corregida del arreglo excede el límite de corriente de entrada FV del MPPT."
            else:
                isc_status = "PASS" if _verified(mppt_attrs) and _equation_status(equations, "EQ-PV-005") == "PASS" else "HOLD"
                isc_message = "La Isc corregida del arreglo está dentro del límite declarado del MPPT." if isc_status == "PASS" else "La comparación numérica es admisible, pero la evidencia o la ecuación de Isc aún no están revisadas."
        add(
            "MPPT-ISC-LIMIT",
            "Conversión FV–DC",
            "Isc del arreglo frente a corriente máxima de entrada FV del MPPT",
            isc_status,
            isc_message,
            severity="CRITICAL",
            required_evidence="Isc OEM, coeficiente térmico, Np, temperatura de diseño y límite de corriente de entrada FV para la variante exacta. El límite transitorio de 1 s no sustituye el límite continuo/Isc.",
        )

        array_power = _lookup("pv_dc_power_estimate_w", values, selected_components, {"pv_module"})
        array_nameplate_power, array_nameplate_evidence_ok, array_nameplate_basis = _pv_array_nameplate_power(
            selected_components, values
        )
        battery_nominal = _lookup("battery_voltage_nominal_v", values, selected_components, {"battery", "battery_rack"})
        battery_voltage = _number(battery_nominal.get("value"))
        voltage_suffix = "24v" if battery_voltage is not None and battery_voltage >= 18.0 else "12v" if battery_voltage is not None and battery_voltage > 0 else None

        # OEM manuals distinguish recommended PV array nameplate power (up to 1.5×
        # rated charge power) from maximum instantaneous PV input power.
        array_limit_id = f"pv_array_power_max_at_{voltage_suffix}_w" if voltage_suffix else None
        array_power_limit = _component_attribute(mppt, array_limit_id) if array_limit_id else {}
        if array_nameplate_power is None or array_power_limit.get("value") is None:
            array_power_status = "HOLD"
            array_power_message = "Faltan Pmax OEM del módulo, Ns/Np explícitos o límite OEM de potencia de placa del arreglo."
        else:
            maximum_array = _number(array_power_limit.get("value"))
            if maximum_array is None:
                array_power_status = "HOLD"
                array_power_message = "El límite OEM de potencia máxima recomendada del arreglo no es numérico."
            elif array_nameplate_power > maximum_array:
                array_power_status = "FAIL" if _verified(array_power_limit) and array_nameplate_evidence_ok else "HOLD"
                array_power_message = (
                    f"Potencia de placa del arreglo {array_nameplate_power:g} W supera el máximo OEM recomendado "
                    f"{maximum_array:g} W para el bus de batería."
                )
            else:
                array_power_status = "PASS" if _verified(array_power_limit) and array_nameplate_evidence_ok else "HOLD"
                array_power_message = (
                    f"Potencia de placa {array_nameplate_power:g} W dentro del máximo OEM {maximum_array:g} W. "
                    f"{array_nameplate_basis}"
                )
        add(
            "MPPT-PV-ARRAY-POWER",
            "Conversión FV–DC",
            "Potencia nominal de placa FV (Ns×Np×Pmax) frente al máximo recomendado de arreglo",
            array_power_status,
            array_power_message,
            severity="CRITICAL",
            required_evidence="Pmax OEM revisado por MPN, Ns/Np explícitos y Max. PV Array Power del manual del MPPT para el bus de batería. No confundir con potencia instantánea máxima de entrada.",
        )

        input_power_limit_id = f"pv_input_power_max_at_{voltage_suffix}_w" if voltage_suffix else None
        input_power_limit = _component_attribute(mppt, input_power_limit_id) if input_power_limit_id else {}
        if array_power.get("value") is None or input_power_limit.get("value") is None:
            input_power_status = "HOLD"
            input_power_message = "Falta la potencia DC estimada del escenario o el límite OEM de potencia máxima instantánea de entrada FV."
        else:
            estimated_input = _number(array_power.get("value"))
            maximum_input = _number(input_power_limit.get("value"))
            if estimated_input is None or maximum_input is None:
                input_power_status = "HOLD"
                input_power_message = "La potencia DC estimada o el límite instantáneo del MPPT no es numérico."
            elif estimated_input > maximum_input:
                input_power_status = "WARNING" if _verified(input_power_limit) else "HOLD"
                input_power_message = (
                    f"El escenario estima {estimated_input:g} W frente a {maximum_input:g} W de potencia instantánea de entrada. "
                    "El controlador limita potencia/corriente y puede recortar energía; verificar que la potencia nominal del arreglo "
                    "permanezca dentro del máximo recomendado de placa."
                    if input_power_status == "WARNING" else
                    "La potencia estimada supera el límite instantáneo, pero la evidencia OEM no está revisada."
                )
            else:
                input_power_status = "PASS" if _verified(input_power_limit) else "HOLD"
                input_power_message = (
                    f"Potencia instantánea estimada {estimated_input:g} W dentro del máximo de entrada {maximum_input:g} W."
                    if input_power_status == "PASS" else
                    "Comparación dentro del límite, pendiente de revisión OEM."
                )
        add(
            "MPPT-PV-INPUT-POWER",
            "Conversión FV–DC",
            "Potencia DC instantánea estimada frente al máximo de entrada FV del MPPT",
            input_power_status,
            input_power_message,
            severity="CRITICAL",
            required_evidence="Potencia DC calculada para el escenario y Max. PV Input Power del MPPT a la tensión nominal de batería. Si se supera, cuantificar limitación/clipping; la potencia nominal del arreglo debe respetar el máximo recomendado del manual.",
        )

        rated_charge_power_id = f"pv_rated_charge_power_max_at_{voltage_suffix}_w" if voltage_suffix else None
        rated_charge_power = _component_attribute(mppt, rated_charge_power_id) if rated_charge_power_id else {}
        if array_power.get("value") is None or rated_charge_power.get("value") is None:
            rated_charge_status = "HOLD"
            rated_charge_message = "Falta la potencia DC estimada del escenario o la potencia nominal de carga MPPT."
        else:
            available = _number(array_power.get("value"))
            rated = _number(rated_charge_power.get("value"))
            if available is None or rated is None:
                rated_charge_status = "HOLD"
                rated_charge_message = "La potencia estimada o el rating nominal de carga no es numérico."
            elif available > rated:
                rated_charge_status = "WARNING" if _verified(rated_charge_power) else "HOLD"
                rated_charge_message = (
                    f"Potencia estimada {available:g} W > potencia nominal de carga {rated:g} W: el MPPT limita la carga "
                    "al rating nominal; revisar energía recortada."
                    if rated_charge_status == "WARNING" else
                    "La potencia supera el rating de carga y falta evidencia OEM revisada."
                )
            else:
                rated_charge_status = "PASS" if _verified(rated_charge_power) else "HOLD"
                rated_charge_message = (
                    f"Potencia estimada {available:g} W dentro del rating nominal de carga {rated:g} W."
                    if rated_charge_status == "PASS" else
                    "Comparación dentro del rating, pendiente de revisión OEM."
                )
        add(
            "MPPT-RATED-CHARGE-POWER",
            "Conversión FV–DC",
            "Potencia estimada frente a potencia nominal de carga MPPT",
            rated_charge_status,
            rated_charge_message,
            severity="MAJOR",
            required_evidence="Potencia DC del escenario y potencia nominal de carga del MPPT exacto. El oversizing de placa se comprueba por separado.",
        )

        charge_status = _equation_status(equations, "EQ-MPPT-002")
        add(
            "MPPT-BATTERY-CHARGE-COORDINATION",
            "Conversión FV–DC / BESS",
            "Coordinación de corriente de carga MPPT–batería/BMS",
            charge_status,
            "Corriente de carga verificada frente a los límites de MPPT y batería/BMS."
            if charge_status == "PASS" else
            "Falta cerrar la corriente de carga del punto operativo y/o el límite de carga OEM del BMS.",
            severity="CRITICAL",
            required_evidence="Icharge calculada, límite MPPT, límite BMS/batería, tensión objetivo y condiciones térmicas.",
        )
        if str(mppt.get("model") or "").upper() == "XTRA2210N-XDS2":
            add(
                "MPPT-EXACT-VARIANT",
                "Evidencia OEM",
                "Revisión exacta de EPEVER XTRA2210N-XDS2",
                "HOLD",
                "La evidencia disponible corresponde a la familia XTRA-N; siguen pendientes la revisión física XDS2, pinout y mapa de registros.",
                severity="MAJOR",
                required_evidence="Etiqueta física, revisión de hardware/firmware y manual que vincule expresamente la variante XDS2.",
                reference="EPEVER XTRA-N datasheet y manual V4.6; equivalencia XDS2 por confirmar.",
            )

    # 4. Battery energy, charge/discharge, autonomy and BMS.
    if battery is None:
        add(
            "BESS-MISSING",
            "Almacenamiento",
            "Sistema de almacenamiento",
            "HOLD",
            "No se ha seleccionado una batería/BESS.",
            severity="CRITICAL",
        )
    else:
        for equation_id, title, evidence in (
            ("EQ-BAT-001", "Consistencia de energía nominal del módulo", "Vnom, capacidad Ah y energía nominal OEM con misma condición."),
            ("EQ-BAT-002", "Energía utilizable del banco", "DoD de diseño limitada por DoD máxima OEM/BMS, SOH y energía nominal."),
            ("EQ-BAT-004", "Autonomía ante la carga AC", "Energía utilizable, eficiencia del inversor en el punto de operación y perfil de carga."),
        ):
            status = _equation_status(equations, equation_id)
            add(
                "BESS-" + equation_id,
                "Almacenamiento",
                title,
                status,
                "La ecuación está resuelta." if status == "PASS" else
                "No se puede aprobar esta magnitud sin todos los parámetros físicos y su procedencia.",
                severity="CRITICAL" if equation_id != "EQ-BAT-004" else "MAJOR",
                required_evidence=evidence,
            )
        if _lookup("battery_charge_current_max_a", values, selected_components, {"battery", "bms"}).get("value") is None:
            add(
                "BESS-CHARGE-CURRENT-RATING",
                "Almacenamiento / BMS",
                "Límite OEM de corriente de carga de batería/BMS",
                "HOLD",
                "No se ha registrado el límite máximo de corriente de carga de la batería o de su BMS.",
                severity="CRITICAL",
                required_evidence="Corriente máxima de carga y condiciones permitidas por MPN, temperatura, SOC y revisión.",
            )
        if _lookup("bms_peak_duration_s", values, selected_components, {"battery", "bms"}).get("value") is None:
            add(
                "BESS-BMS-PEAK-DURATION",
                "Almacenamiento / BMS",
                "Duración admisible de corriente pico del BMS",
                "HOLD",
                "El valor de corriente pico declarado no determina cuánto tiempo puede entregarse ni el retardo de disparo del BMS.",
                severity="CRITICAL",
                required_evidence="Curva I(t), duración de pico, retardo de protección, SOC, temperatura e impedancia de batería.",
            )

    # 5. Inverter operating limits and AC load interface.
    if inverter is not None:
        continuous_rating = _lookup("inverter_continuous_power_w", values, selected_components, {"inverter", "hybrid_inverter"})
        load_power = _aggregate_ac_load_power(selected_components, values)
        if continuous_rating.get("value") is None or load_power.get("value") is None:
            add(
                "INV-CONTINUOUS-LOAD",
                "Conversión DC/AC",
                "Potencia continua del inversor frente a demanda AC",
                "HOLD",
                "Falta una potencia continua OEM o una demanda AC definida en la frontera del sistema.",
                severity="CRITICAL",
                required_evidence="Potencia coincidente declarada para el escenario o suma de cargas seleccionadas × cantidades; perfil temporal/simultaneidad, PF, tensión, fases y rating continuo/derating del inversor.",
            )
        else:
            rating = _number(continuous_rating.get("value"))
            demand = _number(load_power.get("value"))
            if rating is None or demand is None:
                status = "HOLD"
                message = "La potencia de carga o el rating no es numérico y finito."
            elif demand > rating:
                status = "FAIL" if _verified(continuous_rating) else "HOLD"
                message = "La demanda declarada supera el rating continuo del inversor." if status == "FAIL" else "La demanda supera el rating publicado, pero la fuente no tiene revisión de ingeniería."
            elif _verified(continuous_rating):
                status = "WARNING"
                message = f"La demanda coincidente de {demand:g} W cabe en la potencia continua publicada ({rating:g} W); faltan perfil temporal/simultaneidad, PF, temperatura, tensión DC y margen de diseño."
            else:
                status = "HOLD"
                message = f"La demanda coincidente calculada es {demand:g} W frente a {rating:g} W, pero el rating OEM no está revisado por ingeniería."
            add(
                "INV-CONTINUOUS-LOAD",
                "Conversión DC/AC",
                "Potencia continua del inversor frente a demanda AC",
                status,
                message,
                severity="CRITICAL",
                required_evidence="Perfil de carga de la aplicación (sin potencia fija predeterminada), demanda coincidente por paso temporal, PF, temperatura/derating y curva OEM de potencia continua.",
            )

        surge_power = _lookup("load_surge_power_required_w", values, selected_components)
        surge_duration = _lookup("load_surge_duration_required_s", values, selected_components)
        if surge_power.get("value") is None or surge_duration.get("value") is None:
            add(
                "INV-LOAD-SURGE",
                "Conversión DC/AC",
                "Capacidad de arranque y sobrecarga",
                "HOLD",
                "No existe un perfil de arranque de cargas. La potencia continua no representa el arranque de motores, bombas o compresores.",
                severity="CRITICAL",
                required_evidence="Potencia transitoria, duración, factor de potencia, corriente de arranque y secuencia de arranque.",
            )
        else:
            rated_surge = _lookup("inverter_surge_power_w", values, selected_components, {"inverter", "hybrid_inverter"})
            rated_duration = _lookup("inverter_surge_duration_s", values, selected_components, {"inverter", "hybrid_inverter"})
            if rated_surge.get("value") is None or rated_duration.get("value") is None:
                add(
                    "INV-OEM-SURGE-RATING",
                    "Conversión DC/AC",
                    "Rating OEM de sobrecarga",
                    "HOLD",
                    "No se ha registrado el rating de sobrecarga y su duración en el punto correspondiente.",
                    severity="CRITICAL",
                    required_evidence="Curva P(t), duración, tensión DC, temperatura y condición de ensayo del fabricante.",
                )
            else:
                req_p, max_p = _number(surge_power.get("value")), _number(rated_surge.get("value"))
                req_t, max_t = _number(surge_duration.get("value")), _number(rated_duration.get("value"))
                status = "HOLD"
                message = "Faltan valores numéricos finitos para comparar el evento transitorio."
                if None not in (req_p, max_p, req_t, max_t):
                    if req_p > max_p or req_t > max_t:
                        status = "FAIL" if _verified(rated_surge) and _verified(rated_duration) else "HOLD"
                        message = "La demanda transitoria rebasa el sobre de sobrecarga declarado." if status == "FAIL" else "La demanda transitoria rebasa el rating publicado, pendiente de validar evidencia OEM."
                    else:
                        status = "WARNING"
                        message = "El evento cabe en potencia y duración declaradas; falta coordinación DC–batería/BMS y derating térmico."
                add(
                    "INV-OEM-SURGE-RATING",
                    "Conversión DC/AC",
                    "Rating OEM de sobrecarga frente al arranque",
                    status,
                    message,
                    severity="CRITICAL",
                    required_evidence="Curvas de carga, tiempo, temperatura, tensión DC, potencia y PF.",
                )

        surge_coordination = _equation_status(equations, "EQ-INV-003")
        add(
            "INV-BMS-SURGE-COORDINATION",
            "Conversión DC/AC / BESS",
            "Coordinación dinámica inversor–batería–BMS",
            surge_coordination,
            "La coordinación de corriente y duración está verificada."
            if surge_coordination == "PASS" else
            "No se puede inferir coordinación comparando solamente potencia pico del inversor con corriente pico del BMS.",
            severity="CRITICAL",
            required_evidence="I_DC(t), V_batería bajo carga, eficiencia de sobrecarga, I_BMS(t), SOC y temperatura.",
        )

        output_options_v = _lookup("inverter_output_voltage_options_v", values, selected_components, {"inverter", "hybrid_inverter"})
        output_options_hz = _lookup("inverter_output_frequency_options_hz", values, selected_components, {"inverter", "hybrid_inverter"})
        if output_options_v.get("value") is not None and output_options_hz.get("value") is not None:
            add(
                "INV-AC-LOAD-INTERFACE",
                "Interfaz AC",
                "Tensión, frecuencia, fases y esquema de neutro",
                "HOLD",
                "El catálogo contiene opciones del inversor, pero no se ha seleccionado y contrastado una salida con la tensión, frecuencia, fases y esquema de puesta a tierra de las cargas.",
                severity="CRITICAL",
                required_evidence="Tensión y frecuencia de cada carga, número de fases, conductores, esquema de neutro, protección y manual exacto del inversor.",
            )

    # 6. DC voltage window and conductor voltage-drop coordination.
    batt_vmin = _lookup("battery_voltage_min_v", values, selected_components, {"battery", "battery_rack"})
    batt_vmax = _lookup("battery_voltage_max_v", values, selected_components, {"battery", "battery_rack"})
    inv_vmin = _lookup("dc_input_voltage_min_v", values, selected_components, {"inverter", "hybrid_inverter"})
    inv_vmax = _lookup("dc_input_voltage_max_v", values, selected_components, {"inverter", "hybrid_inverter"})
    if all(x.get("value") is not None for x in (batt_vmin, batt_vmax, inv_vmin, inv_vmax)):
        bmin, bmax, imin, imax = map(_number, (batt_vmin.get("value"), batt_vmax.get("value"), inv_vmin.get("value"), inv_vmax.get("value")))
        if None in (bmin, bmax, imin, imax):
            status, message = "HOLD", "La ventana DC contiene límites no numéricos."
        elif max(bmin, imin) > min(bmax, imax):
            status = "FAIL" if all(_verified(x) for x in (batt_vmin, batt_vmax, inv_vmin, inv_vmax)) else "HOLD"
            message = "No existe intersección entre la ventana de batería y la entrada DC del inversor."
        else:
            status = "PASS" if all(_verified(x) for x in (batt_vmin, batt_vmax, inv_vmin, inv_vmax)) else "HOLD"
            message = "Existe intersección estática de ventanas DC; esto no demuestra tensión suficiente bajo carga."
        add(
            "DC-BATTERY-INVERTER-WINDOW",
            "Interfaz DC batería–inversor",
            "Intersección de ventanas de tensión",
            status,
            message,
            severity="CRITICAL",
            required_evidence="Ventanas OEM revisadas, tensión mínima bajo carga, caída DC, BMS cutoff y condiciones de temperatura.",
        )
        if bmin < imin:
            add(
                "DC-LOW-VOLTAGE-CUTOFF",
                "Interfaz DC batería–inversor",
                "Coordinación del corte por baja tensión",
                "WARNING",
                "El límite inferior publicado de la batería está por debajo del mínimo de entrada del inversor; el inversor puede desconectarse antes del límite inferior de batería. Debe coordinarse el umbral del sistema.",
                required_evidence="Tensión terminal bajo carga, caída de cable, respuesta BMS y umbral de alarma/corte.",
            )
    else:
        add(
            "DC-BATTERY-INVERTER-WINDOW",
            "Interfaz DC batería–inversor",
            "Intersección de ventanas de tensión",
            "HOLD",
            "Faltan límites de tensión de batería o del inversor para comprobar la intersección DC.",
            severity="CRITICAL",
            required_evidence="Vmin/Vmax de batería/BMS y Vin,min/Vin,max del inversor para la variante exacta.",
        )

    cable = _first_component(selected_components, "cable")
    conductor_study = study_results.get("conductor_protection") or {}
    conductor_status = str(conductor_study.get("release_status") or "HOLD").upper()
    if conductor_status not in {"PASS", "WARNING", "HOLD", "FAIL"}:
        conductor_status = "HOLD"
    scope_complete = conductor_study.get("scope_complete") is True
    if conductor_status == "PASS" and not scope_complete:
        conductor_status = "HOLD"
    registered_circuits = conductor_study.get("registered_circuits", len(conductor_study.get("circuits", {})))
    declared_circuits = conductor_study.get("declared_total_circuits")
    add(
        "CABLE-AMPACITY-DROP-FAULT",
        "Conductores",
        "Ampacidad, caída de tensión y cortocircuito",
        conductor_status,
        (
            f"Estudio de circuitos registrado: {registered_circuits}/{declared_circuits} circuitos. "
            "La liberación sólo es válida para el alcance declarado y las filas normativas/equipo que fueron revisadas."
        ) if conductor_study else (
            "No hay estudios de conductor por circuito. La sección no se aprueba sin material, aislamiento, longitud, método de instalación, agrupamiento, temperatura, ampacidad corregida, caída de tensión, Icc y tiempo de despeje."
        ),
        severity="CRITICAL",
        required_evidence="Registro de todos los circuitos DC/AC, método de instalación, tabla de ampacidad exacta, factores de corrección, ΔU, Icc mínimo/máximo, curva y tiempo de despeje, k adiabático y terminales.",
    )

    # 7. Protection, isolation, earthing and surge protection.
    protection_gates = (
        ("PROT-DC-OVERCURRENT", "Protección contra sobrecorriente DC", ("dc_fuse",), "Fusibles gPV/ramal/batería coordinados con Isc, corriente inversa, cable, tensión DC y capacidad de corte."),
        ("PROT-AC-OVERCURRENT", "Protección contra sobrecorriente AC", ("circuit_breaker",), "Curva, In, Icu/Ics, tensión, fases, Icc y coordinación con conductor/inversor."),
        ("PROT-ISOLATION", "Seccionamiento y aislamiento", ("disconnect_switch", "dc_disconnect"), "Dispositivo de aislamiento DC/AC, categoría de utilización, tensión/corriente y capacidad de corte."),
        ("PROT-SPD", "Protección contra sobretensiones", ("spd",), "Evaluación de riesgo, topología de tierra, Ucpv/Uc, Up, tipo, ubicación y longitud de cable."),
        ("PROT-EARTHING", "Puesta a tierra y equipotencialidad", ("grounding_conductor", "protective_earth_bar", "protective_bonding_kit", "earth_electrode"), "Esquema IT/TN/TT, PE, continuidad, electrodos, equipotencialidad y coordinación OEM."),
        ("PROT-RCD", "Protección diferencial / vigilancia de aislamiento", ("rcd",), "Tipo de diferencial o IMD aplicable al inversor, topología de neutro, corrientes residuales y documentación OEM."),
    )
    circuit_records = list((conductor_study.get("circuits") or {}).values())
    dc_circuit_records = [item for item in circuit_records if str(item.get("circuit_domain") or "").upper() in {"PV-DC", "BATTERY-DC", "DC"}]
    ac_circuit_records = [item for item in circuit_records if str(item.get("circuit_domain") or "").upper() in {"AC", "AC-LV"}]
    gpv_study = study_results.get("pv_string_fuse") or {}
    earth_study = study_results.get("earth_fault_protection") or {}
    spd_study = study_results.get("spd_coordination") or {}

    for check_id, title, types, evidence in protection_gates:
        found = any(c.get("component_type_id") in types for c in selected_components.values())
        status = "HOLD"
        message = "No hay una validación cerrada de este subsistema. "
        if check_id == "PROT-DC-OVERCURRENT":
            device_statuses = [
                str((item.get("protection_coordination") or {}).get("release_status") or "HOLD").upper()
                for item in dc_circuit_records
            ]
            if not dc_circuit_records:
                message += "Falta al menos un estudio de protección DC de los circuitos FV/batería aplicables."
            elif any(value == "FAIL" for value in device_statuses):
                status = "FAIL"
                message += "Una o más coordinaciones DC incumplen los criterios introducidos."
            elif any(value == "HOLD" for value in device_statuses) or not scope_complete:
                message += "Los estudios DC están incompletos o sin evidencia revisada."
            else:
                status = "PASS" if all(value == "PASS" for value in device_statuses) else "WARNING"
                message += "Las coordinaciones de sobrecorriente DC del alcance declarado tienen resultado revisado."
            if gpv_study:
                gpv_status = str(gpv_study.get("release_status") or "HOLD").upper()
                if gpv_status in {"FAIL", "HOLD"}:
                    status = "FAIL" if gpv_status == "FAIL" else "HOLD"
                    message += f" Filtro gPV: {gpv_status}."
        elif check_id == "PROT-AC-OVERCURRENT":
            device_statuses = [
                str((item.get("protection_coordination") or {}).get("release_status") or "HOLD").upper()
                for item in ac_circuit_records
            ]
            if not ac_circuit_records:
                message += "Falta al menos un estudio de protección de circuitos AC."
            elif any(value == "FAIL" for value in device_statuses):
                status = "FAIL"
                message += "Una o más coordinaciones AC incumplen los criterios introducidos."
            elif any(value == "HOLD" for value in device_statuses) or not scope_complete:
                message += "Los estudios AC están incompletos o sin evidencia revisada."
            else:
                status = "PASS" if all(value == "PASS" for value in device_statuses) else "WARNING"
                message += "Las coordinaciones de sobrecorriente AC del alcance declarado tienen resultado revisado."
        elif check_id == "PROT-SPD":
            status = str(spd_study.get("release_status") or "HOLD").upper()
            message = (
                "La coordinación de Uc/Ucpv y Up efectivo frente a Uw se calculó con datos y evidencia revisados."
                if status == "PASS" else
                "La coordinación SPD no está cerrada o incumple las relaciones declaradas. El cálculo no sustituye evaluación de riesgo, selección de tipo/ubicación ni coordinación de respaldo."
            )
        elif check_id == "PROT-EARTHING":
            status = str(earth_study.get("release_status") or "HOLD").upper()
            message = (
                f"Verificación de desconexión automática para esquema {earth_study.get('scheme', 'declarado')} con los parámetros/ensayos introducidos."
                if status == "PASS" else
                "No se ha cerrado el estudio TT/TN con mediciones, curva del dispositivo y criterio normativo de la instalación."
            )
        elif check_id == "PROT-RCD":
            if earth_study.get("scheme") == "TT":
                status = str(earth_study.get("release_status") or "HOLD").upper()
                message = "La condición RA·IΔn ≤ UL se ha comprobado con el diferencial y resistencia de electrodo declarados; faltan/pueden faltar los ensayos de tiempo de disparo."
            else:
                message += "La aplicabilidad del RCD/IMD, tipo y comportamiento del neutro debe documentarse para el inversor exacto; una prueba TN no determina automáticamente que el RCD sea N/A."
        elif check_id == "PROT-ISOLATION":
            message += "Hay un elemento en el BOM, pero falta comprobar su rating, categoría de utilización, capacidad de aislamiento y procedimiento de bloqueo."
        add(
            check_id,
            "Protecciones y seguridad",
            title,
            status,
            message,
            severity="CRITICAL",
            required_evidence=evidence,
        )

    # Engineering-study integrations: temporal battery profile, pulse model, load starts and thermal derating.
    battery_dispatch = study_results.get("battery_dispatch") or {}
    if battery is not None:
        dispatch_status = str(battery_dispatch.get("release_status") or "HOLD").upper()
        add(
            "BESS-DISPATCH-PROFILE",
            "Almacenamiento",
            "Balance temporal de energía, SOC y límites BMS",
            dispatch_status if dispatch_status in {"PASS", "WARNING", "HOLD", "FAIL"} else "HOLD",
            (
                "El perfil temporal se ha calculado con eficiencias, límites de corriente y banda SOC explícitos."
                if dispatch_status == "PASS" else
                "Falta un perfil horario/subhorario, condiciones de batería/BMS o el escenario presenta energía no servida/corriente fuera del límite."
            ),
            severity="CRITICAL",
            required_evidence="Perfil PV/carga con paso temporal y frontera definida, capacidad utilizable/DoD/SOH, eficiencias del punto operativo y corrientes BMS por MPN/revisión.",
        )
        pulse = study_results.get("battery_pulse_2rc") or {}
        add(
            "BESS-DYNAMIC-VOLTAGE-SAG",
            "Almacenamiento",
            "Respuesta dinámica de tensión bajo pulso (ECM 2RC)",
            str(pulse.get("release_status") or "HOLD"),
            "El modelo 2RC produce una tensión terminal mínima, pero requiere identificación/validación del ECM por SOC, temperatura, envejecimiento y MPN; no sustituye al BMS.",
            severity="MAJOR",
            required_evidence="OCV(SOC,T), R0, R1/C1, R2/C2 identificados por ensayo y validación fuera de muestra, curva de descarga y umbral/corte BMS.",
        )
    thermal_study = study_results.get("thermal_derating") or {}
    if selected_components:
        thermal_status = str(thermal_study.get("release_status") or "HOLD").upper()
        add(
            "THERMAL-OEM-DERATING",
            "Térmico y ambiente",
            "Derating OEM y límites ambientales combinados",
            thermal_status if thermal_status in {"PASS", "WARNING", "HOLD", "FAIL"} else "HOLD",
            "Se ha evaluado una curva OEM dentro de su dominio y los límites de temperatura/altitud/humedad declarados."
            if thermal_status == "PASS" else
            "Falta una curva de derating válida para cada equipo crítico, o el punto de sitio está fuera de la envolvente documentada.",
            severity="CRITICAL",
            required_evidence="Curvas OEM T×altitud cuando exista interacción, MPN/revisión, ventilación, humedad, IP, radiación solar, corrosión y montaje.",
        )
    motor_study = study_results.get("motor_start") or {}
    if any(c.get("component_type_id") in {"ac_motor", "pump"} for c in selected_components.values()):
        motor_status = str(motor_study.get("release_status") or "HOLD").upper()
        add(
            "LOAD-MOTOR-START",
            "Cargas y conversión DC/AC",
            "Arranque de motor/bomba frente al sobre transitorio",
            motor_status if motor_status in {"PASS", "WARNING", "HOLD", "FAIL"} else "HOLD",
            "La corriente y duración del arranque se contrastaron con el sobre transitorio suministrado del inversor."
            if motor_status == "PASS" else
            "El motor/bomba requiere corriente y duración de arranque medidas/OEM, PF de arranque y curvas del inversor/starter; no se usa un multiplicador genérico.",
            severity="CRITICAL",
            required_evidence="Placa y curva de motor, método de arranque, Iarranque(t), FP de arranque, tensión durante aceleración, límite P/I(t) del inversor y repetición de ciclos.",
        )
    lifecycle_study = study_results.get("lifecycle_economics") or {}
    lifecycle_status = str(lifecycle_study.get("release_status") or "HOLD").upper()
    add(
        "BIZ-LIFECYCLE-COST",
        "Empresa y ciclo de vida",
        "TCO/NPC y LCOE con flujos anuales explícitos",
        lifecycle_status if lifecycle_status in {"PASS", "WARNING", "HOLD", "FAIL"} else "HOLD",
        "El análisis económico utiliza series anuales de OPEX, mantenimiento, reposiciones y energía AC entregada con base real/nominal declarada."
        if lifecycle_status == "PASS" else
        "Falta CAPEX trazable, calendario de reemplazo, energía entregada, base monetaria y revisión financiera/ingeniería.",
        severity="MAJOR",
        required_evidence="Cotizaciones vigentes, flujos reales/nominales consistentes, año base, energía a frontera AC definida, reposiciones y valor residual.",
    )
    selectivity = study_results.get("protection_selectivity") or {}
    if selectivity:
        selectivity_status = str(selectivity.get("release_status") or "HOLD").upper()
        add(
            "PROT-TIME-CURRENT-SELECTIVITY",
            "Protecciones y seguridad",
            "Selectividad por curvas tiempo-corriente",
            selectivity_status if selectivity_status in {"PASS", "WARNING", "HOLD", "FAIL"} else "HOLD",
            "Se han comparado curvas downstream/upstream en el intervalo de corrientes declarado."
            if selectivity_status == "PASS" else
            "La selectividad no ha sido demostrada en el rango completo de falla o las curvas no están validadas para settings/revisiones instaladas.",
            severity="MAJOR",
            required_evidence="Curvas OEM con tolerancias, configuración real, corriente de falla mínima/máxima, energía pasante y márgenes de selectividad.",
        )

    # 8. Thermal/environmental and product qualification.
    max_cell = _lookup("maximum_cell_temperature_c", values, selected_components)
    if max_cell.get("value") is None:
        add(
            "THERMAL-HOT-CELL",
            "Térmico y ambiente",
            "Temperatura máxima de célula",
            "HOLD",
            "No está definida la condición térmica caliente requerida para comprobar Vmp, potencia y derating.",
            required_evidence="Temperatura de diseño del sitio, irradiancia, montaje/ventilación y condición OEM de módulo.",
        )
    for component, label in ((pv, "Módulo FV"), (mppt, "MPPT"), (battery, "Batería"), (inverter, "Inversor")):
        if component is None:
            continue
        attrs = _component_attribute(component, "operating_temperature_max_c")
        if attrs.get("value") is None:
            add(
                "ENV-" + label.upper().replace(" ", "-"),
                "Térmico y ambiente",
                "Límite ambiental/derating — " + label,
                "HOLD",
                "No se ha registrado el rango ambiental y la curva de derating de la variante exacta.",
                required_evidence="Temperatura de operación, altitud, ventilación, humedad, IP y curvas de derating OEM.",
            )

    # OEM minimum protective-earth conductor cross-section.
    pe_conductors = [
        item for item in selected_components.values()
        if item.get("component_type_id") == "grounding_conductor"
    ]
    pe_minimum = _lookup(
        "protective_ground_min_section_mm2", values, selected_components,
        {"inverter", "hybrid_inverter"},
    )
    if not pe_conductors:
        add(
            "PE-OEM-MINIMUM-SECTION",
            "Puesta a tierra",
            "Sección mínima OEM del conductor de protección",
            "HOLD",
            "No hay un conductor PE seleccionado para contrastar con el mínimo del inversor. El candidato RHONA H07V-K 1.5 mm² no debe liberarse como PE.",
            severity="CRITICAL",
            required_evidence="Seleccionar un conductor PE cuya sección y construcción cumplan el manual del inversor y la sección calculada por esquema de tierra, falla, tiempo y normativa.",
            reference="EPEVER IPower-Plus User Manual V3.4, instrucciones de seguridad: sección del conductor de tierra de protección ≥4 mm².",
        )
    elif pe_minimum.get("value") is None:
        add(
            "PE-OEM-MINIMUM-SECTION",
            "Puesta a tierra",
            "Sección mínima OEM del conductor de protección",
            "HOLD",
            "Hay un conductor PE seleccionado, pero falta el mínimo OEM aplicable del inversor.",
            severity="CRITICAL",
            required_evidence="Mínimo de sección del conductor PE en el manual exacto del inversor y cálculo por la norma/esquema aplicables.",
        )
    else:
        minimum_section = _number(pe_minimum.get("value"))
        pe_statuses = []
        pe_messages = []
        for conductor in pe_conductors:
            section_record = _component_attribute(conductor, "conductor_cross_section_mm2")
            selected_section = _number(section_record.get("value"))
            if selected_section is None or minimum_section is None:
                pe_statuses.append("HOLD")
                pe_messages.append(f"{conductor.get('model') or 'PE'}: falta sección numérica.")
            elif selected_section < minimum_section:
                pe_statuses.append("FAIL" if _verified(pe_minimum) and _verified(section_record) else "HOLD")
                pe_messages.append(
                    f"{conductor.get('model') or 'PE'}: {selected_section:g} mm² por debajo del mínimo OEM de {minimum_section:g} mm²."
                )
            else:
                evidence_ok = _verified(pe_minimum) and _verified(section_record)
                pe_statuses.append("PASS" if evidence_ok else "HOLD")
                pe_messages.append(
                    f"{conductor.get('model') or 'PE'}: {selected_section:g} mm² frente a mínimo OEM de {minimum_section:g} mm²."
                )
        pe_status = "FAIL" if "FAIL" in pe_statuses else "HOLD" if "HOLD" in pe_statuses else "PASS"
        add(
            "PE-OEM-MINIMUM-SECTION",
            "Puesta a tierra",
            "Sección PE frente al mínimo OEM del inversor",
            pe_status,
            " ".join(pe_messages),
            severity="CRITICAL",
            required_evidence="Sección PE seleccionada, exigencia mínima OEM revisada, y verificación independiente por esquema de tierra, corriente/tiempo de defecto y norma aplicable.",
            reference="EPEVER IPower-Plus User Manual V3.4, sección de seguridad/puesta a tierra; mínimo 4 mm².",
        )

    # OEM-specific battery fuse placement and AC neutral/PE constraints.
    if inverter is not None:
        battery_fuse = selected_components.get("battery_main_fuse")
        if battery_fuse is None:
            battery_fuse = next(
                (
                    item for slot, item in selected_components.items()
                    if slot == "battery_main_fuse"
                    or "battery_main_fuse" in (item.get("applicable_slots") or [])
                ),
                None,
            )
        fuse_required = _component_attribute(inverter, "battery_fuse_fast_acting_required")
        fuse_max_distance = _component_attribute(inverter, "battery_fuse_max_distance_mm")
        fuse_fast_acting = _component_attribute(battery_fuse or {}, "fuse_fast_acting")
        fuse_distance = _lookup("battery_fuse_distance_from_battery_mm", values, selected_components)

        fuse_states: list[str] = []
        fuse_messages: list[str] = []
        if battery_fuse is None:
            fuse_states.append("HOLD")
            fuse_messages.append("No hay fusible principal de batería seleccionado.")
        if fuse_required.get("value") is not True:
            fuse_states.append("HOLD")
            fuse_messages.append("Falta el requisito OEM revisado de fusible de actuación rápida.")
        elif fuse_fast_acting.get("value") is None:
            fuse_states.append("HOLD")
            fuse_messages.append("El MPN seleccionado no tiene clasificada/verificada su característica de actuación rápida.")
        elif fuse_fast_acting.get("value") is not True:
            state = "FAIL" if _verified(fuse_required) and _verified(fuse_fast_acting) else "HOLD"
            fuse_states.append(state)
            fuse_messages.append("El dispositivo seleccionado no satisface el requisito OEM de actuación rápida.")
        elif not (_verified(fuse_required) and _verified(fuse_fast_acting)):
            fuse_states.append("HOLD")
            fuse_messages.append("La característica rápida está declarada, pero falta revisión documental/OEM.")
        else:
            fuse_states.append("PASS")
            fuse_messages.append("La característica de actuación rápida está documentada y revisada.")

        fuse_rated_current = _component_attribute(battery_fuse or {}, "rated_current_a")
        inverter_rated_input_current = _component_attribute(inverter, "inverter_rated_input_current_a")
        input_current_basis_verified = False
        input_current_basis = ""
        input_a = _number(inverter_rated_input_current.get("value"))
        if input_a is not None:
            input_current_basis_verified = _verified(inverter_rated_input_current)
            input_current_basis = "corriente nominal DC declarada por OEM"
        else:
            # Derive the conservative DC input current at rated AC output, minimum
            # battery end-of-discharge voltage and minimum rated efficiency. Do not
            # invent an OEM input-current nameplate value when the manual omits it.
            rated_output = _component_attribute(inverter, "inverter_continuous_power_w")
            efficiency = _component_attribute(inverter, "inverter_rated_efficiency_min_pct")
            battery_for_fuse = _first_component(selected_components, "battery", "battery_rack")
            end_voltage = _component_attribute(battery_for_fuse or {}, "battery_voltage_end_of_discharge_v")
            output_w = _number(rated_output.get("value"))
            efficiency_pct = _number(efficiency.get("value"))
            end_voltage_v = _number(end_voltage.get("value"))
            if (
                output_w is not None and output_w > 0
                and efficiency_pct is not None and 0 < efficiency_pct <= 100
                and end_voltage_v is not None and end_voltage_v > 0
            ):
                input_a = output_w / (end_voltage_v * efficiency_pct / 100.0)
                input_current_basis_verified = (
                    _verified(rated_output)
                    and _verified(efficiency)
                    and _verified(end_voltage)
                )
                input_current_basis = (
                    f"I_DC=P_AC/(V_bat,min·η_min)={output_w:g}/"
                    f"({end_voltage_v:g}·{efficiency_pct:g}%)"
                )
            else:
                input_current_basis = "No se pudo derivar I_DC: faltan potencia continua, eficiencia mínima OEM o tensión final de descarga."
        fuse_a = _number(fuse_rated_current.get("value"))
        if fuse_a is None or input_a is None or fuse_a <= 0 or input_a <= 0:
            fuse_states.append("HOLD")
            fuse_messages.append(
                "Falta el calibre del fusible o una base trazable de corriente DC del inversor para comprobar el múltiplo OEM 2.0–2.5×. "
                + input_current_basis
            )
        else:
            lower_a, upper_a = 2.0 * input_a, 2.5 * input_a
            if fuse_a < lower_a or fuse_a > upper_a:
                state = "FAIL" if _verified(fuse_rated_current) and input_current_basis_verified else "HOLD"
                fuse_states.append(state)
                fuse_messages.append(
                    f"Fusible {fuse_a:g} A fuera del intervalo OEM 2.0–2.5× de I_DC={input_a:.2f} A "
                    f"({lower_a:.2f}–{upper_a:.2f} A). Base: {input_current_basis}."
                )
            elif _verified(fuse_rated_current) and input_current_basis_verified:
                fuse_states.append("PASS")
                fuse_messages.append(
                    f"Fusible {fuse_a:g} A dentro del intervalo OEM 2.0–2.5× de I_DC={input_a:.2f} A "
                    f"({lower_a:.2f}–{upper_a:.2f} A). Base: {input_current_basis}."
                )
            else:
                fuse_states.append("HOLD")
                fuse_messages.append(
                    "El calibre está dentro del intervalo numérico, pero falta revisión de las fuentes de la corriente DC de diseño. "
                    + input_current_basis
                )

        if fuse_max_distance.get("value") is None:
            fuse_states.append("HOLD")
            fuse_messages.append("Falta la distancia máxima entre batería y fusible exigida por el manual.")
        elif fuse_distance.get("value") is None:
            fuse_states.append("HOLD")
            fuse_messages.append("Falta registrar la distancia física real entre el borne de batería y el fusible.")
        else:
            max_mm = _number(fuse_max_distance.get("value"))
            actual_mm = _number(fuse_distance.get("value"))
            if max_mm is None or actual_mm is None or actual_mm < 0:
                fuse_states.append("HOLD")
                fuse_messages.append("La distancia del fusible o el límite OEM no es numérico/válido.")
            elif actual_mm > max_mm:
                state = "FAIL" if _verified(fuse_max_distance) and _verified(fuse_distance) else "HOLD"
                fuse_states.append(state)
                fuse_messages.append(
                    f"El fusible está a {actual_mm:g} mm de la batería; el máximo OEM es {max_mm:g} mm."
                )
            elif _verified(fuse_max_distance) and _verified(fuse_distance):
                fuse_states.append("PASS")
                fuse_messages.append(
                    f"Distancia de instalación {actual_mm:g} mm dentro del máximo OEM de {max_mm:g} mm."
                )
            else:
                fuse_states.append("HOLD")
                fuse_messages.append("La distancia está dentro del límite numérico, pero falta revisión de la medición o de la fuente OEM.")
        fuse_gate_status = (
            "FAIL" if "FAIL" in fuse_states
            else "HOLD" if "HOLD" in fuse_states or not fuse_states
            else "PASS"
        )
        add(
            "PROT-BATTERY-FAST-FUSE",
            "Protecciones y seguridad DC",
            "Fusible rápido en el lado de batería y ubicación",
            fuse_gate_status,
            " ".join(fuse_messages),
            severity="CRITICAL",
            required_evidence="MPN y curva tiempo-corriente que prueben actuación rápida; corriente nominal de entrada del inversor exacto y calibre del fusible dentro del intervalo OEM 2.0–2.5×; distancia física medida batería–fusible ≤150 mm; coordinación con BMS, conductor, corriente de falla e I²t.",
            reference="EPEVER IPower-Plus User Manual V3.4, instrucciones eléctricas (p. 2 impresa) y secuencia de cableado (p. 26 impresa): fusible rápido en batería y distancia máxima 150 mm.",
        )

        neutral_allowed = _component_attribute(inverter, "ac_output_neutral_ground_bond_allowed")
        neutral_bond = _lookup("ac_neutral_ground_bond_present", values, selected_components)
        neutral_value = _number(neutral_bond.get("value"))
        neutral_status = "HOLD"
        neutral_message = "Falta documentar el esquema de salida AC y si existe unión entre neutro N y PE."
        allowed_value = neutral_allowed.get("value")
        if allowed_value not in (True, False):
            neutral_status = "HOLD"
            neutral_message = "Falta una declaración OEM revisada sobre si el inversor permite unir N con PE."
        elif neutral_value not in (0.0, 1.0):
            neutral_status = "HOLD"
            neutral_message = "Registrar la condición real de salida: 0 = N sin unión a PE; 1 = N unido a PE, respaldado por plano/inspección."
        elif allowed_value is False and neutral_value == 1.0:
            neutral_status = "FAIL" if _verified(neutral_allowed) and _verified(neutral_bond) else "HOLD"
            neutral_message = "Se declara una unión N–PE prohibida por el fabricante para esta serie IPower-Plus."
        elif _verified(neutral_allowed) and _verified(neutral_bond):
            neutral_status = "PASS"
            neutral_message = (
                "La condición de unión N–PE está documentada y coincide con el permiso OEM."
                if allowed_value else
                "Se documenta que la salida N no está unida a PE, conforme a la prohibición OEM de IPower-Plus."
            )
        else:
            neutral_status = "HOLD"
            neutral_message = "La condición declarada aún no cuenta con evidencia de instalación y revisión OEM suficiente."
        add(
            "INV-AC-NEUTRAL-GROUND-BOND",
            "Interfaz AC y puesta a tierra",
            "Unión del neutro de salida AC con PE",
            neutral_status,
            neutral_message,
            severity="CRITICAL",
            required_evidence="Diagrama de salida AC, esquema de tierra, inspección/continuidad N–PE y documentación exacta de la variante IPower-Plus.",
            reference="EPEVER IPower-Plus User Manual V3.4, §6.3, conexión de cargas (p. 26 impresa): la salida N no se debe conectar a tierra; si se requiere ese esquema, el manual indica la serie IPower-Plus-B.",
        )

    # 9. Standards, conformity and jurisdiction.
    if str(country or "").strip().casefold() in {"pe", "peru", "perú"}:
        add(
            "NORM-PE-NTP-IEC-60364-7-712-2025",
            "Normativa Perú",
            "Aplicabilidad de NTP-IEC 60364-7-712:2025",
            "HOLD",
            "La norma peruana es la referencia nacional para instalaciones FV de baja tensión, pero el proyecto aún necesita una matriz requisito–plano–cálculo–ensayo con edición, cláusula, evidencia y responsable.",
            severity="CRITICAL",
            required_evidence="Matriz de cumplimiento de la NTP-IEC 60364-7-712:2025 y demás partes del CNE/NTP aplicables al emplazamiento.",
            reference="INACAL: NTP-IEC 60364-7-712:2025.",
        )
    else:
        add(
            "NORM-JURISDICTION",
            "Normativa",
            "Jurisdicción y marco normativo del proyecto",
            "HOLD",
            "No se ha declarado la jurisdicción. No se deben aplicar tablas, factores o criterios de otra jurisdicción por defecto.",
            severity="CRITICAL",
            required_evidence="País, autoridad competente, código eléctrico aplicable, ediciones adoptadas y requisitos del propietario/operador.",
        )

    add(
        "NORM-IEC-62548-1-2025",
        "Normativa FV",
        "Matriz de cumplimiento del campo FV",
        "HOLD",
        "IEC 62548-1:2023+AMD1:2025 cubre el array FV, cableado DC, dispositivos de protección, seccionamiento y puesta a tierra; no sustituye la evaluación del almacenamiento, las cargas ni la red de distribución AC/DC.",
        severity="CRITICAL",
        required_evidence="Matriz de cláusulas aplicables al campo FV y PCE, cálculos, planos, inspecciones y ensayos.",
        reference="IEC 62548-1:2023+AMD1:2025 CSV.",
    )
    add(
        "NORM-BATTERY-CONFORMITY",
        "Normativa de almacenamiento",
        "Seguridad y conformidad del módulo Li-ion/BESS",
        "HOLD",
        "No se ha incorporado evidencia de ensayo/conformidad de seguridad del modelo exacto de batería ni de su aplicación estacionaria.",
        severity="CRITICAL",
        required_evidence="Certificados/declaraciones y reportes de ensayo del MPN exacto; evaluar IEC 62619:2022 e IEC 63056:2020 según alcance y jurisdicción.",
        reference="IEC 62619:2022; IEC 63056:2020.",
    )
    add(
        "NORM-PCE-CONFORMITY",
        "Normativa de conversión",
        "Seguridad del equipo de conversión de potencia",
        "HOLD",
        "La potencia nominal y la compatibilidad eléctrica no sustituyen la evidencia de seguridad del convertidor exacto.",
        severity="CRITICAL",
        required_evidence="Declaración/certificado y ensayos de seguridad del inversor exacto; comprobar la edición aplicable de IEC 62109 y su adopción local.",
        reference="IEC 62109-1:2026; edición particular de inversores sujeta a verificación.",
    )

    # 10. OEM evidence, commissioning, procurement and operations.
    unreviewed = [
        c for c in selected_components.values()
        if not c.get("manufacturer") or not c.get("model")
        or c.get("record_status") != "VERIFIED_OEM"
    ]
    no_selected_equipment = not bool(selected_components)
    add(
        "EVIDENCE-EXACT-MPN-REVISION",
        "Evidencia OEM",
        "Identidad exacta de producto, revisión y trazabilidad",
        "HOLD" if no_selected_equipment or unreviewed else "PASS",
        "No hay equipos seleccionados; no se puede declarar cerrada la trazabilidad OEM."
        if no_selected_equipment else
        "Hay equipos sin identidad MPN/revisión/expediente OEM revisado."
        if unreviewed else
        "Todos los equipos tienen estado VERIFIED_OEM en su registro.",
        severity="MAJOR",
        required_evidence="Fabricante, MPN completo/sufijo, revisión HW/FW, ficha/manual, fecha, página, fragmento y revisión de ingeniería.",
    )

    quote_register = study_results.get("commercial_bom") or {}
    quotes = quote_register.get("quotes") or []
    quote_by_mpn = {str(item.get("mpn") or "").strip().casefold(): item for item in quotes}
    missing_quotes = [
        str(component.get("model") or component.get("component_id") or "Equipo")
        for component in selected_components.values()
        if str(component.get("model") or "").strip().casefold() not in quote_by_mpn
    ]
    quote_statuses = [str(item.get("status") or "HOLD").upper() for item in quotes]
    if no_selected_equipment:
        commercial_status = "HOLD"
        commercial_message = "No hay equipos seleccionados; todavía no existe una BOM que pueda costearse."
    elif missing_quotes:
        commercial_status = "HOLD"
        commercial_message = "Faltan cotizaciones exactas para: " + ", ".join(missing_quotes[:8]) + "."
    elif not quotes:
        commercial_status = "HOLD"
        commercial_message = "No se ha registrado ninguna cotización verificable."
    else:
        commercial_status = max(quote_statuses, key=lambda value: _STATUS_ORDER.get(value, 2))
        commercial_message = "Las cotizaciones se han auditado con MPN, proveedor, vigencia, Incoterm, flete, impuestos, garantía y entrega."
    add(
        "BIZ-COMMERCIAL-BOM",
        "Empresa y ciclo de vida",
        "BOM costeada, disponibilidad y suministro",
        commercial_status if commercial_status in {"PASS", "WARNING", "HOLD", "FAIL"} else "HOLD",
        commercial_message,
        severity="MAJOR",
        required_evidence="Oferta por MPN exacto y cantidad, precio/moneda, FX fechado, validez, stock, lead time, Incoterm y lugar, flete, tributos/importación, garantía y entrega Perú.",
    )
    add(
        "OPS-COMMISSIONING-MAINTENANCE",
        "Operación y mantenimiento",
        "Puesta en servicio, aceptación y mantenimiento",
        "HOLD",
        "No existe todavía un protocolo aprobado de inspección, pruebas iniciales, aceptación, periodicidad de mantenimiento, repuestos y gestión de fin de vida.",
        severity="MAJOR",
        required_evidence="Plan FAT/SAT, ensayos eléctricos, torque/continuidad/aislamiento/polaridad, configuración OEM, acta de aceptación, O&M y repuestos.",
    )

    connectivity_profiles = [
        profile
        for component in selected_components.values()
        for profile in (component.get("connectivity_profiles") or [])
        if isinstance(profile, dict)
    ]
    unverified_connectivity = [
        profile for profile in connectivity_profiles
        if str(profile.get("verification_status") or "").upper() not in _VERIFIED_STATES
    ]
    add(
        "OPS-COMMS-NATIVE-TELEMETRY",
        "Operación y observabilidad",
        "Conectividad y telemetría OEM nativa",
        "WARNING" if unverified_connectivity else "PASS" if connectivity_profiles else "HOLD",
        "Hay perfiles de comunicación cuya variante, pinout, mapa de registros o pruebas no están verificados."
        if unverified_connectivity else
        "Hay perfiles de comunicación declarados." if connectivity_profiles else
        "No hay perfiles OEM de comunicación/telemetría registrados.",
        severity="MINOR",
        required_evidence="MPN/revisión exactos, interfaz física, pinout, protocolo, mapa de registros, lectura de prueba y condiciones de aislamiento.",
        scope="OBSERVABILITY_NOT_POWER_SAFETY",
    )

    counts = Counter(item["status"] for item in checks)
    overall = max(
        ("PASS", "WARNING", "HOLD", "FAIL"),
        key=lambda status: _STATUS_ORDER[status] if counts[status] else -1,
    )
    # Use the highest-severity status actually present; an empty report is never a PASS.
    if not checks:
        overall = "HOLD"
    domain_summary: list[dict[str, Any]] = []
    for domain in dict.fromkeys(item["domain"] for item in checks):
        domain_items = [item for item in checks if item["domain"] == domain]
        domain_counts = Counter(item["status"] for item in domain_items)
        domain_status = max(
            ("PASS", "WARNING", "HOLD", "FAIL"),
            key=lambda status: _STATUS_ORDER[status] if domain_counts[status] else -1,
        )
        domain_summary.append({
            "domain": domain,
            "status": domain_status,
            "pass": domain_counts["PASS"],
            "warning": domain_counts["WARNING"],
            "hold": domain_counts["HOLD"],
            "fail": domain_counts["FAIL"],
            "total": len(domain_items),
        })

    return {
        "overall_status": overall,
        "counts": {
            "PASS": counts["PASS"],
            "WARNING": counts["WARNING"],
            "HOLD": counts["HOLD"],
            "FAIL": counts["FAIL"],
            "TOTAL": len(checks),
        },
        "domain_summary": domain_summary,
        "checks": checks,
        "release_allowed": overall == "PASS",
        "policy": (
            "FAIL = incompatibilidad demostrada; HOLD = evidencia o cálculo crítico pendiente; "
            "WARNING = condición de diseño que requiere aceptación/mitigación; PASS = verificación cerrada "
            "con datos y evidencia revisados. Un resultado PASS no sustituye inspección ni aprobación profesional."
        ),
    }
