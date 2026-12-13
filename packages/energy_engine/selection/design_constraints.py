from __future__ import annotations

import math
from typing import Any

from energy_engine.catalog.registry import get_attributes


_VALID_OPERATORS = {"==", "!=", ">=", "<=", ">", "<", "between", "in", "not_in"}
_INTEGER_VARIABLES = {
    "series_module_count",
    "parallel_string_count",
    "battery_modules_series_count",
    "battery_strings_parallel_count",
    "inverter_units_series_count",
    "inverter_units_parallel_count",
    "mppt_controller_unit_count",
    "inverter_total_unit_count",
}


def _record(values: dict[str, Any], variable_id: str) -> dict[str, Any]:
    raw = values.get(variable_id)
    if isinstance(raw, dict):
        return raw
    return {"value": raw, "unit": None, "verification_status": "USER_DECLARED"}


def _as_finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def evaluate_design_constraints(
    values: dict[str, Any],
    constraints: list[dict[str, Any]],
) -> dict[str, Any]:
    """Evaluate explicit hard/soft constraints with unit and discrete-type checks.

    Supported operators: ==, !=, >=, <=, >, <, between, in, not_in.
    Numeric limits are never silently clipped or substituted.
    """
    definitions = {item["id"]: item for item in get_attributes() if item.get("id")}
    results: list[dict[str, Any]] = []

    for index, constraint in enumerate(constraints):
        variable_id = str(constraint.get("variable_id") or "")
        operator = str(constraint.get("operator") or "")
        severity = str(constraint.get("severity") or "HARD").upper()
        result: dict[str, Any] = {
            "constraint_id": constraint.get("constraint_id") or f"CONSTRAINT-{index + 1:03d}",
            "variable_id": variable_id,
            "operator": operator,
            "severity": severity,
            "source": constraint.get("source"),
            "source_reference": constraint.get("source_reference"),
            "message": "",
        }

        definition = definitions.get(variable_id)
        if definition is None:
            result.update(status="HOLD", message="Variable no registrada en el catálogo canónico.")
            results.append(result)
            continue
        if operator not in _VALID_OPERATORS:
            result.update(status="HOLD", message=f"Operador no admitido: {operator}.")
            results.append(result)
            continue

        current = _record(values, variable_id)
        actual = current.get("value")
        expected_unit = str(constraint.get("unit") or definition.get("unit") or "").strip()
        actual_unit = str(current.get("unit") or "").strip()
        catalog_unit = str(definition.get("unit") or "").strip()
        result.update(
            label=definition.get("label") or variable_id,
            actual=actual,
            actual_unit=actual_unit or None,
            required_unit=expected_unit or None,
            verification_status=current.get("verification_status", "UNKNOWN"),
        )

        if actual is None:
            result.update(status="HOLD", message="No hay valor conocido para evaluar esta restricción.")
            results.append(result)
            continue

        if expected_unit and catalog_unit and expected_unit.casefold() != catalog_unit.casefold():
            result.update(
                status="HOLD",
                message=f"La unidad de la restricción ({expected_unit}) no coincide con la unidad canónica ({catalog_unit}).",
            )
            results.append(result)
            continue
        if actual_unit and expected_unit and actual_unit.casefold() != expected_unit.casefold():
            result.update(
                status="HOLD",
                message=f"La unidad del valor ({actual_unit}) no coincide con la unidad requerida ({expected_unit}).",
            )
            results.append(result)
            continue

        value_type = definition.get("value_type")
        numeric_actual = _as_finite_number(actual)
        numeric_expected = _as_finite_number(constraint.get("value"))
        if value_type in {"number", "integer"} and numeric_actual is None:
            result.update(status="HOLD", message="El valor actual no es numérico o no es finito.")
            results.append(result)
            continue
        if value_type == "integer" and numeric_actual is not None and not numeric_actual.is_integer():
            result.update(status="FAIL", message="La variable es discreta: no admite cantidades fraccionarias.")
            results.append(result)
            continue

        try:
            if operator == "between":
                lower = _as_finite_number(constraint.get("lower"))
                upper = _as_finite_number(constraint.get("upper"))
                if lower is None or upper is None or lower > upper:
                    raise ValueError("El intervalo requiere límites finitos y lower ≤ upper.")
                passed = lower <= numeric_actual <= upper if numeric_actual is not None else (
                    constraint.get("lower") <= actual <= constraint.get("upper")
                )
                result.update(lower=lower, upper=upper)
            elif operator in {"in", "not_in"}:
                allowed = constraint.get("values")
                if not isinstance(allowed, list) or not allowed:
                    raise ValueError("La lista de valores permitidos/prohibidos está vacía.")
                passed = actual in allowed
                if operator == "not_in":
                    passed = not passed
                result["values"] = allowed
            elif numeric_actual is not None:
                if numeric_expected is None:
                    raise ValueError("El límite requerido debe ser numérico y finito.")
                operations = {
                    "==": numeric_actual == numeric_expected,
                    "!=": numeric_actual != numeric_expected,
                    ">=": numeric_actual >= numeric_expected,
                    "<=": numeric_actual <= numeric_expected,
                    ">": numeric_actual > numeric_expected,
                    "<": numeric_actual < numeric_expected,
                }
                passed = operations[operator]
                result["required"] = numeric_expected
            else:
                expected = constraint.get("value")
                if operator not in {"==", "!="}:
                    raise ValueError("Una variable categórica solo admite == o !=.")
                passed = actual == expected if operator == "==" else actual != expected
                result["required"] = expected
        except (TypeError, ValueError) as exc:
            result.update(status="HOLD", message=str(exc))
            results.append(result)
            continue

        result.update(
            status="PASS" if passed else ("FAIL" if severity == "HARD" else "WARNING"),
            message="Restricción satisfecha." if passed else "El valor rebasa o contradice el límite definido.",
        )
        results.append(result)

    hard_failures = sum(item["status"] == "FAIL" and item["severity"] == "HARD" for item in results)
    hard_holds = sum(item["status"] == "HOLD" and item["severity"] == "HARD" for item in results)
    warnings = sum(item["status"] == "WARNING" or item["severity"] == "SOFT" and item["status"] == "FAIL" for item in results)
    overall = "FAIL" if hard_failures else "HOLD" if hard_holds else "PASS_WITH_WARNINGS" if warnings else "PASS"
    return {
        "status": overall,
        "constraint_count": len(results),
        "hard_failures": hard_failures,
        "hard_holds": hard_holds,
        "warnings": warnings,
        "results": results,
    }


def base_design_constraints() -> list[dict[str, Any]]:
    """Minimum physically meaningful counts using each variable's canonical unit."""
    canonical_units = {
        item["id"]: str(item.get("unit") or "—")
        for item in get_attributes()
        if item.get("id")
    }
    constraints: list[dict[str, Any]] = []
    for variable_id in sorted(_INTEGER_VARIABLES):
        if variable_id in {"inverter_units_series_count", "inverter_units_parallel_count", "mppt_controller_unit_count"}:
            continue
        constraints.append({
            "constraint_id": f"BASE-{variable_id.upper()}-MIN",
            "variable_id": variable_id,
            "operator": ">=",
            "value": 1,
            "unit": canonical_units.get(variable_id, "—"),
            "severity": "HARD",
            "source": "BASE_PHYSICAL_DISCRETENESS",
            "source_reference": "Positive integer equipment counts",
        })
    return constraints


def derive_selected_component_constraints(
    selected_components: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return evidenced topology rules plus unresolved product-specific review gates."""
    constraints: list[dict[str, Any]] = []
    review_gates: list[dict[str, Any]] = []

    has_ip500_12 = any(
        str(item.get("manufacturer") or "").strip().casefold() == "epever"
        and str(item.get("model") or "").strip().casefold() == "ip500-12-plus"
        for item in selected_components.values()
    )
    has_litech_12v = any(
        str(item.get("manufacturer") or "").strip().casefold() == "litech"
        and str(item.get("model") or "").strip().casefold() == "lp12100gb001"
        for item in selected_components.values()
    )

    for component in selected_components.values():
        manufacturer = str(component.get("manufacturer") or "").strip().casefold()
        model = str(component.get("model") or "").strip().casefold()

        if component.get("component_type_id") == "inverter":
            review_gates.extend([
                {
                    "gate_id": f"INVERTER-{model.upper()}-SERIES-PERMISSION",
                    "component": component.get("model"),
                    "status": "HOLD",
                    "requirement": "Confirmar en la documentación OEM que la conexión en serie está expresamente permitida para este modelo.",
                    "reason": "La conexión en serie de unidades de inversor no se asume por similitud de tensión o potencia.",
                    "condition_variable": "inverter_units_series_count",
                    "condition_operator": ">",
                    "condition_value": 1,
                },
                {
                    "gate_id": f"INVERTER-{model.upper()}-PARALLEL-PERMISSION",
                    "component": component.get("model"),
                    "status": "HOLD",
                    "requirement": "Confirmar en la documentación OEM el paralelismo, sincronización, cableado, número máximo de unidades y reparto de carga.",
                    "reason": "La conexión en paralelo de inversores requiere soporte explícito del fabricante.",
                    "condition_variable": "inverter_units_parallel_count",
                    "condition_operator": ">",
                    "condition_value": 1,
                },
            ])

        if manufacturer == "epever" and model == "ip500-12-plus":
            for variable_id, label in (
                ("inverter_units_series_count", "Unidades de inversor en serie"),
                ("inverter_units_parallel_count", "Unidades de inversor en paralelo"),
                ("inverter_total_unit_count", "Cantidad física total de inversores"),
            ):
                constraints.append({
                    "constraint_id": f"OEM-IP500-12-PLUS-{variable_id.upper()}",
                    "variable_id": variable_id,
                    "operator": "==",
                    "value": 1,
                    "unit": "—",
                    "severity": "HARD",
                    "source": "OEM_MANUAL",
                    "source_reference": "EPEVER IPower-Plus User Manual V3.4, safety instructions, page 2",
                    "message": f"{label}: el IP500-12-Plus solo admite funcionamiento independiente.",
                })

        if manufacturer == "litech" and model == "lp12100gb001":
            if has_ip500_12:
                constraints.append({
                    "constraint_id": "OEM-IP500-12-LITECH-BATTERY-SERIES-COUNT",
                    "variable_id": "battery_modules_series_count",
                    "operator": "==",
                    "value": 1,
                    "unit": "1",
                    "severity": "HARD",
                    "source": "OEM_VOLTAGE_INTERSECTION",
                    "source_reference": "EPEVER IPower-Plus User Manual V3.4, IP500-12 input range 10.8–16.0 V; LiTech LP12100GB001, 10.0–14.6 V",
                    "message": "Un módulo LiTech LP12100GB001 (12.8 V nominal) corresponde al bus de 12 V del IP500-12-Plus; no se permite apilar módulos en serie en esta combinación.",
                })
            review_gates.append({
                "gate_id": "LITECH-LP12100GB001-STRING-PARALLEL-LIMITS",
                "component": "LP12100GB001",
                "status": "HOLD",
                "requirement": "Confirmar por documento OEM los máximos de baterías en serie/paralelo, sincronización BMS y condiciones de conexión Daisy-Chain.",
                "reason": "El fabricante publica Daisy-Chain y comunicaciones, pero la página pública consultada no define el máximo de unidades ni los límites de cada topología.",
                "source": "https://litechpower.com/product/lifepo4-12v-12-8v-100ah-battery-pack-lp12100gb001/",
                "condition_variable": "battery_strings_parallel_count",
                "condition_operator": ">",
                "condition_value": 1,
            })
            review_gates.append({
                "gate_id": "LITECH-LP12100GB001-BMS-SURGE-DURATION",
                "component": "LP12100GB001 integrated BMS",
                "status": "HOLD",
                "requirement": "Obtener duración admisible de 320 A de pico y curva/corte del BMS para coordinar el surge de 5 s del inversor.",
                "reason": "La ficha pública informa corriente de pico, pero no la duración máxima.",
                "source": "https://litechpower.com/product/lifepo4-12v-12-8v-100ah-battery-pack-lp12100gb001/",
            })

        if manufacturer == "epever" and model == "xtra2210n-xds2":
            review_gates.append({
                "gate_id": "EPEVER-XTRA2210N-XDS2-EXACT-VARIANT",
                "component": "XTRA2210N-XDS2",
                "status": "HOLD",
                "requirement": "Confirmar que los límites del manual XTRA-N aplican a la variante XDS2 y su revisión de hardware/firmware.",
                "reason": "Los límites eléctricos documentados para XTRA2210N no deben transferirse a un sufijo o revisión diferente sin confirmar equivalencia OEM.",
                "source": "https://www.epever.com/wp-content/uploads/2021/04/XTRA-N-Manual-EN-V4.6.pdf",
            })

    if has_ip500_12 and has_litech_12v:
        constraints.append({
            "constraint_id": "IP500-12-LITECH-LOADED-DC-VOLTAGE",
            "variable_id": "battery_terminal_voltage_under_load_min_v",
            "operator": ">=",
            "value": 10.8,
            "unit": "V",
            "severity": "HARD",
            "source": "OEM_VOLTAGE_INTERSECTION",
            "source_reference": "EPEVER IPower-Plus User Manual V3.4 (10.8–16.0 V input) + LiTech LP12100GB001 (10.0–14.6 V battery range)",
            "message": "La tensión mínima en terminales del inversor bajo carga debe mantenerse ≥10.8 V tras la caída del circuito DC.",
        })

    return constraints, review_gates


def derive_selected_topology_values(
    selected_components: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Seed physical counts without treating inverter topology as a PV-string topology."""
    values: dict[str, dict[str, Any]] = {}
    for component in selected_components.values():
        manufacturer = str(component.get("manufacturer") or "").strip().casefold()
        model = str(component.get("model") or "").strip().casefold()
        quantity = _as_finite_number(component.get("quantity", 1))
        count = int(quantity) if quantity is not None and quantity.is_integer() and quantity >= 1 else 0

        is_inverter = component.get("component_type_id") == "inverter" or (
            manufacturer == "epever" and model == "ip500-12-plus"
        )
        if is_inverter and count >= 1:
            values["inverter_total_unit_count"] = {
                "value": count,
                "unit": "—",
                "verification_status": "USER_DECLARED",
                "provenance": {
                    "component_id": component.get("component_id"),
                    "method": "physical BOM quantity; independent of PV string count",
                },
            }
            values["inverter_units_series_count"] = {
                "value": 1,
                "unit": "—",
                "verification_status": "USER_DECLARED",
                "provenance": {
                    "component_id": component.get("component_id"),
                    "method": "no series stacking assumed for inverter AC outputs",
                },
            }
            values["inverter_units_parallel_count"] = {
                "value": count,
                "unit": "—",
                "verification_status": "USER_DECLARED_CANDIDATE" if count > 1 else "USER_DECLARED",
                "provenance": {
                    "component_id": component.get("component_id"),
                    "method": "candidate parallel arrangement only; OEM authorization remains a separate gate",
                },
            }

        if manufacturer == "epever" and model == "ip500-12-plus" and count >= 1:
            values["dc_input_voltage_min_v"] = {
                "value": 10.8,
                "unit": "V",
                "verification_status": "VERIFIED_FROM_SOURCE",
                "provenance": {
                    "source": "EPEVER IPower-Plus User Manual V3.4",
                    "page": 43,
                    "url": "https://www.epever.com/wp-content/uploads/2021/09/IPower-Plus-Manual-EN-V3.4.pdf",
                    "source_location": "DC input voltage range, page 43",
                },
            }
            values["dc_input_voltage_max_v"] = {
                "value": 16.0,
                "unit": "V",
                "verification_status": "VERIFIED_FROM_SOURCE",
                "provenance": {
                    "source": "EPEVER IPower-Plus User Manual V3.4",
                    "page": 43,
                    "url": "https://www.epever.com/wp-content/uploads/2021/09/IPower-Plus-Manual-EN-V3.4.pdf",
                    "source_location": "DC input voltage range, page 43",
                },
            }

        if component.get("component_type_id") == "mppt_controller" and count >= 1:
            values["mppt_controller_unit_count"] = {
                "value": count,
                "unit": "—",
                "verification_status": "USER_DECLARED",
                "provenance": {"component_id": component.get("component_id")},
            }

        if manufacturer == "litech" and model == "lp12100gb001":
            values["battery_voltage_range_min_v"] = {
                "value": 10.0,
                "unit": "V",
                "verification_status": "VERIFIED_FROM_SOURCE",
                "provenance": {
                    "source": "LiTech LP12100GB001 product specification",
                    "url": "https://litechpower.com/product/lifepo4-12v-12-8v-100ah-battery-pack-lp12100gb001/",
                    "source_location": "Operating voltage range: 10.0–14.6 V",
                },
            }
            values["battery_voltage_range_max_v"] = {
                "value": 14.6,
                "unit": "V",
                "verification_status": "VERIFIED_FROM_SOURCE",
                "provenance": {
                    "source": "LiTech LP12100GB001 product specification",
                    "url": "https://litechpower.com/product/lifepo4-12v-12-8v-100ah-battery-pack-lp12100gb001/",
                    "source_location": "Operating voltage range: 10.0–14.6 V",
                },
            }

        if manufacturer == "litech" and model == "lp12100gb001" and count == 1:
            values["battery_modules_series_count"] = {
                "value": 1,
                "unit": "1",
                "verification_status": "INFERRED",
                "provenance": {"component_id": component.get("component_id")},
            }
            values["battery_strings_parallel_count"] = {
                "value": 1,
                "unit": "1",
                "verification_status": "INFERRED",
                "provenance": {"component_id": component.get("component_id")},
            }
    return values


def evaluate_topology_review_gates(
    values: dict[str, Any],
    gates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Resolve conditional documentation gates; missing evidence remains HOLD."""
    results: list[dict[str, Any]] = []
    for gate in gates:
        result = dict(gate)
        variable_id = gate.get("condition_variable")
        if not variable_id:
            result["evaluation_status"] = "HOLD"
            result["evaluation_message"] = "Requiere documentación OEM adicional."
            results.append(result)
            continue
        actual = _record(values, str(variable_id)).get("value")
        threshold = gate.get("condition_value")
        operator = gate.get("condition_operator")
        if actual is None:
            result["evaluation_status"] = "HOLD"
            result["evaluation_message"] = f"Falta {variable_id} para resolver la condición."
        else:
            numeric_actual = _as_finite_number(actual)
            numeric_threshold = _as_finite_number(threshold)
            if numeric_actual is None or numeric_threshold is None:
                result["evaluation_status"] = "HOLD"
                result["evaluation_message"] = "La condición no tiene valores numéricos finitos."
            else:
                passed = {
                    ">": numeric_actual > numeric_threshold,
                    ">=": numeric_actual >= numeric_threshold,
                    "<": numeric_actual < numeric_threshold,
                    "<=": numeric_actual <= numeric_threshold,
                    "==": numeric_actual == numeric_threshold,
                }.get(operator)
                if passed is None:
                    result["evaluation_status"] = "HOLD"
                    result["evaluation_message"] = f"Operador de condición desconocido: {operator}."
                elif passed:
                    result["evaluation_status"] = "HOLD"
                    result["evaluation_message"] = "La condición se activa; requiere evidencia adicional antes de aprobar."
                else:
                    result["evaluation_status"] = "PASS"
                    result["evaluation_message"] = "La condición condicional no se activa."
        results.append(result)
    return results


def calculate_series_parallel_totals(values: dict[str, Any]) -> dict[str, Any]:
    """Calculate array/battery unit totals only when both integer factors are known."""
    def count(name: str) -> int | None:
        value = _record(values, name).get("value")
        numeric = _as_finite_number(value)
        if numeric is None or not numeric.is_integer() or numeric < 1:
            return None
        return int(numeric)

    pv_series = count("series_module_count")
    pv_parallel = count("parallel_string_count")
    battery_series = count("battery_modules_series_count")
    battery_parallel = count("battery_strings_parallel_count")
    return {
        "pv_module_total_count": pv_series * pv_parallel if pv_series is not None and pv_parallel is not None else None,
        "pv_modules_per_string": pv_series,
        "pv_strings_in_parallel": pv_parallel,
        "battery_module_total_count": battery_series * battery_parallel if battery_series is not None and battery_parallel is not None else None,
        "battery_modules_per_string": battery_series,
        "battery_strings_in_parallel": battery_parallel,
    }



def validate_embedded_electronics_selection(
    selected_components: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Audit the minimum NG-DEMO-165 embedded-acquisition hardware roles."""
    required_slots = {
        "rs485_mppt": "Interface RS-485 aislada dedicada al MPPT",
        "rs485_ac_meter": "Interface RS-485 aislada dedicada al medidor AC",
        "embedded_devkit": "ESP32-S3 DevKit",
        "aux_dc_dc": "Convertidor DC/DC auxiliar 5 V",
        "aux_branch_fuse": "Fusible de rama auxiliar DC",
        "aux_reverse_tvs": "Protección de polaridad inversa / TVS",
        "aux_emi_filter": "Filtro EMI de alimentación",
        "carrier_board": "Placa portadora / backplane",
        "terminal_blocks": "Borneras / terminales",
        "communication_harness": "Cableado de comunicaciones RS-485",
        "electronic_enclosure": "Envolvente electrónica",
    }
    results: list[dict[str, Any]] = []
    for slot_id, label in required_slots.items():
        component = selected_components.get(slot_id)
        if component is None:
            results.append({
                "slot_id": slot_id,
                "component": label,
                "status": "HOLD",
                "message": "No se ha seleccionado un componente para este rol obligatorio.",
            })
        else:
            expected_type = (
                "rs485_transceiver" if slot_id in {"rs485_mppt", "rs485_ac_meter"}
                else "embedded_data_acquisition_devkit" if slot_id == "embedded_devkit"
                else "dc_dc_converter" if slot_id == "aux_dc_dc"
                else "dc_fuse" if slot_id == "aux_branch_fuse"
                else "dc_input_protection" if slot_id == "aux_reverse_tvs"
                else "emi_filter" if slot_id == "aux_emi_filter"
                else "carrier_board" if slot_id == "carrier_board"
                else "terminal_block" if slot_id == "terminal_blocks"
                else "communication_cable" if slot_id == "communication_harness"
                else "electronic_enclosure"
            )
            actual_type = component.get("component_type_id")
            if actual_type != expected_type:
                results.append({
                    "slot_id": slot_id,
                    "component": label,
                    "status": "FAIL",
                    "message": f"Tipo de componente incorrecto: se esperaba {expected_type}, se recibió {actual_type}.",
                })
            else:
                results.append({
                    "slot_id": slot_id,
                    "component": label,
                    "status": "CANDIDATE",
                    "message": (
                        f"{component.get('manufacturer') or 'Fabricante no indicado'} "
                        f"{component.get('model') or ''} registrado; faltan validaciones de rating y montaje."
                    ),
                })

    optional_bms = selected_components.get("rs485_bms")
    results.append({
        "slot_id": "rs485_bms",
        "component": "Interface RS-485 aislada para BMS",
        "status": "OPTIONAL_SELECTED" if optional_bms else "OPTIONAL_NOT_SELECTED",
        "message": (
            "Canal adicional para BMS; falta confirmar pinout, baud rate y mapa Modbus."
            if optional_bms else
            "No se ha incorporado telemetría del BMS. La protección integrada sigue existiendo en la batería."
        ),
    })
    return results


def validate_component_quantity_topology(
    selected_components: dict[str, dict[str, Any]],
    values: dict[str, Any],
) -> list[dict[str, Any]]:
    """Check that the selected commercial unit quantity matches explicit topology counts.

    A product quantity is not a series/parallel decision. It must equal the
    product of independently specified topology dimensions.
    """
    checks: list[dict[str, Any]] = []
    slots = (
        {
            "component_type_id": "pv_module",
            "quantity_key": "pv_module_quantity",
            "series_variable": "series_module_count",
            "parallel_variable": "parallel_string_count",
            "title": "Campo fotovoltaico",
        },
        {
            "component_type_id": "battery",
            "quantity_key": "battery_module_quantity",
            "series_variable": "battery_modules_series_count",
            "parallel_variable": "battery_strings_parallel_count",
            "title": "Banco de baterías",
        },
    )
    for definition in slots:
        matching = [
            item for item in selected_components.values()
            if item.get("component_type_id") == definition["component_type_id"]
        ]
        for component in matching:
            quantity = _as_finite_number(component.get("quantity", 1))
            series_record = _record(values, definition["series_variable"])
            parallel_record = _record(values, definition["parallel_variable"])
            series_count = _as_finite_number(series_record.get("value"))
            parallel_count = _as_finite_number(parallel_record.get("value"))
            result = {
                "component": definition["title"],
                "component_id": component.get("component_id"),
                "manufacturer": component.get("manufacturer"),
                "model": component.get("model"),
                "commercial_quantity": quantity,
                "series_variable": definition["series_variable"],
                "series_count": series_count,
                "parallel_variable": definition["parallel_variable"],
                "parallel_count": parallel_count,
            }
            if quantity is None or not quantity.is_integer() or quantity < 1:
                result.update(status="FAIL", message="La cantidad física comercial debe ser un entero positivo.")
            elif series_count is None or parallel_count is None:
                result.update(status="HOLD", message="Falta definir cuántas unidades van en serie y cuántos strings en paralelo.")
            elif (
                not series_count.is_integer()
                or not parallel_count.is_integer()
                or series_count < 1
                or parallel_count < 1
            ):
                result.update(status="FAIL", message="Las cantidades serie/paralelo deben ser enteros positivos.")
            else:
                topology_total = int(series_count) * int(parallel_count)
                result["topology_total"] = topology_total
                result["series_parallel_notation"] = f"{int(series_count)}S × {int(parallel_count)}P"
                if topology_total == int(quantity):
                    result.update(status="PASS", message="La cantidad comercial coincide con Ns × Np.")
                else:
                    result.update(
                        status="FAIL",
                        message=(
                            f"La cantidad comercial ({int(quantity)}) no coincide con "
                            f"{int(series_count)} × {int(parallel_count)} = {topology_total} unidades."
                        ),
                    )
            checks.append(result)

    for component in selected_components.values():
        if component.get("component_type_id") == "mppt_controller":
            quantity = _as_finite_number(component.get("quantity", 1))
            selected_count = _as_finite_number(_record(values, "mppt_controller_unit_count").get("value"))
            if quantity is None or selected_count is None:
                checks.append({
                    "component": "Controladores MPPT",
                    "component_id": component.get("component_id"),
                    "status": "HOLD",
                    "message": "Falta resolver la cantidad física de controladores MPPT.",
                })
            elif not quantity.is_integer() or not selected_count.is_integer() or int(quantity) != int(selected_count):
                checks.append({
                    "component": "Controladores MPPT",
                    "component_id": component.get("component_id"),
                    "status": "FAIL",
                    "message": "La cantidad física de controladores MPPT no coincide con mppt_controller_unit_count.",
                })
            else:
                checks.append({
                    "component": "Controladores MPPT",
                    "component_id": component.get("component_id"),
                    "status": "PASS",
                    "message": f"{int(quantity)} controlador(es) MPPT seleccionados.",
                })

    for component in selected_components.values():
        if component.get("component_type_id") != "inverter":
            continue
        quantity = _as_finite_number(component.get("quantity", 1))
        total = _as_finite_number(_record(values, "inverter_total_unit_count").get("value"))
        if quantity is None or total is None:
            checks.append({
                "component": "Inversor",
                "component_id": component.get("component_id"),
                "status": "HOLD",
                "message": "No se ha resuelto la cantidad total de unidades de inversor.",
            })
        elif not quantity.is_integer() or not total.is_integer() or int(quantity) != int(total):
            checks.append({
                "component": "Inversor",
                "component_id": component.get("component_id"),
                "status": "FAIL",
                "message": "La cantidad física seleccionada no coincide con inverter_total_unit_count.",
            })
        else:
            series_count = _as_finite_number(_record(values, "inverter_units_series_count").get("value"))
            parallel_count = _as_finite_number(_record(values, "inverter_units_parallel_count").get("value"))
            if series_count is None or parallel_count is None:
                checks.append({
                    "component": "Inversor",
                    "component_id": component.get("component_id"),
                    "status": "HOLD",
                    "message": "Falta definir la cantidad de inversores en serie y en paralelo.",
                })
            elif (
                not series_count.is_integer()
                or not parallel_count.is_integer()
                or int(series_count) * int(parallel_count) != int(quantity)
            ):
                checks.append({
                    "component": "Inversor",
                    "component_id": component.get("component_id"),
                    "status": "FAIL",
                    "message": (
                        f"La topología {series_count:g}S × {parallel_count:g}P no coincide "
                        f"con la cantidad física {int(quantity)}."
                    ),
                })
            else:
                checks.append({
                    "component": "Inversor",
                    "component_id": component.get("component_id"),
                    "status": "PASS",
                    "message": (
                        f"{int(quantity)} unidad(es): {int(series_count)}S × {int(parallel_count)}P. "
                        "Revisar las puertas OEM de conexión en serie/paralelo."
                    ),
                })
    return checks



def enumerate_series_parallel_topologies(
    total_count: int,
    *,
    series_variable: str,
    parallel_variable: str,
    constraints: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Enumerate integer factor pairs, applying hard/soft constraints to each dimension."""
    if isinstance(total_count, bool) or not isinstance(total_count, int) or total_count < 1:
        return []

    relevant_variables = {series_variable, parallel_variable}
    rules = [
        item for item in (constraints or [])
        if item.get("variable_id") in relevant_variables
    ]
    attribute_definitions = {
        item["id"]: item for item in get_attributes() if item.get("id")
    }
    series_unit = attribute_definitions.get(series_variable, {}).get("unit") or "—"
    parallel_unit = attribute_definitions.get(parallel_variable, {}).get("unit") or "—"
    candidates: list[dict[str, Any]] = []
    for series_count in range(1, total_count + 1):
        if total_count % series_count:
            continue
        parallel_count = total_count // series_count
        test_values = {
            series_variable: {
                "value": series_count,
                "unit": series_unit,
                "verification_status": "USER_SELECTED_TOPOLOGY_CANDIDATE",
            },
            parallel_variable: {
                "value": parallel_count,
                "unit": parallel_unit,
                "verification_status": "USER_SELECTED_TOPOLOGY_CANDIDATE",
            },
        }
        report = evaluate_design_constraints(test_values, rules)
        if report["status"] == "FAIL":
            continue
        if report["status"] == "HOLD":
            continue
        candidates.append({
            "series_count": series_count,
            "parallel_count": parallel_count,
            "total_count": total_count,
            "notation": f"{series_count}S × {parallel_count}P",
            "constraint_status": report["status"],
            "warnings": [
                item["message"]
                for item in report["results"]
                if item.get("status") == "WARNING"
            ],
        })
    return candidates
