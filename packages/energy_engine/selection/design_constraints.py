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
    """Minimum physically meaningful counts; project-specific maxima are separate rules."""
    constraints: list[dict[str, Any]] = []
    for variable_id in sorted(_INTEGER_VARIABLES):
        if variable_id in {"inverter_units_series_count", "inverter_units_parallel_count", "mppt_controller_unit_count"}:
            continue
        constraints.append({
            "constraint_id": f"BASE-{variable_id.upper()}-MIN",
            "variable_id": variable_id,
            "operator": ">=",
            "value": 1,
            "unit": "—",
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
    """Seed only physically determined one-device topologies from selected assets."""
    values: dict[str, dict[str, Any]] = {}
    for component in selected_components.values():
        manufacturer = str(component.get("manufacturer") or "").strip().casefold()
        model = str(component.get("model") or "").strip().casefold()
        quantity = component.get("quantity", 1)
        try:
            count = int(quantity)
        except (TypeError, ValueError):
            count = 0
        if manufacturer == "epever" and model == "ip500-12-plus" and count >= 1:
            values["inverter_units_series_count"] = {
                "value": 1,
                "unit": "—",
                "verification_status": "INFERRED_FROM_SINGLE_SELECTED_INVERTER",
                "provenance": {"method": "single selected model instance", "model": component.get("model")},
            }
            values["inverter_units_parallel_count"] = {
                "value": 1,
                "unit": "—",
                "verification_status": "INFERRED_FROM_SINGLE_SELECTED_INVERTER",
                "provenance": {"method": "single selected model instance", "model": component.get("model")},
            }
            values["inverter_total_unit_count"] = {
                "value": count,
                "unit": "—",
                "verification_status": "USER_SELECTED_QUANTITY",
                "provenance": {"component_id": component.get("component_id")},
            }
        if manufacturer == "litech" and model == "lp12100gb001" and count == 1:
            values["battery_modules_series_count"] = {
                "value": 1,
                "unit": "—",
                "verification_status": "INFERRED_SINGLE_BATTERY_PACK",
                "provenance": {"component_id": component.get("component_id")},
            }
            values["battery_strings_parallel_count"] = {
                "value": 1,
                "unit": "—",
                "verification_status": "INFERRED_SINGLE_BATTERY_PACK",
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
