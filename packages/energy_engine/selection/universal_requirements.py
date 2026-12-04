from __future__ import annotations

from typing import Any

from energy_engine.validation.conversion import UnitConversionError, convert_value


VERIFIED_STATES = {
    "OEM_VERIFIED",
    "VERIFIED_FROM_SOURCE",
    "MEASURED",
    "VERIFIED_EXPERIMENTALLY",
}


def evaluate_requirement(component: dict[str, Any], requirement: dict[str, Any]) -> dict[str, Any]:
    """Evaluate one user-defined requirement without assuming a component brand."""
    key = str(requirement.get("attribute", "")).strip()
    attributes = component.get("attributes", [])
    if isinstance(attributes, dict):
        attribute = attributes.get(key)
    else:
        attribute = next((item for item in attributes if item.get("name") == key), None)

    base = {
        "component_id": component.get("component_id"),
        "manufacturer": component.get("manufacturer") or "—",
        "model": component.get("model") or "—",
        "attribute": key,
        "operator": requirement.get("operator"),
        "required_value": requirement.get("value"),
        "unit": requirement.get("unit"),
    }
    if not attribute or attribute.get("value") is None:
        return {**base, "status": "HOLD", "actual_value": None,
                "reason": "El componente no tiene el atributo requerido."}

    value = attribute.get("value")
    actual_unit = attribute.get("unit")
    required_unit = requirement.get("unit")
    if bool(actual_unit) != bool(required_unit):
        return {
            **base, "status": "HOLD", "actual_value": value,
            "actual_unit": actual_unit,
            "reason": "Falta la unidad del valor o del requisito; no se puede demostrar equivalencia dimensional.",
        }

    if actual_unit and required_unit:
        try:
            actual = convert_value(float(value), str(actual_unit), str(required_unit))
            expected = float(requirement["value"])
        except (TypeError, ValueError, KeyError, UnitConversionError) as exc:
            return {
                **base, "status": "HOLD", "actual_value": value,
                "actual_unit": actual_unit,
                "reason": f"No se puede convertir y comparar las unidades: {exc}",
            }
    elif not actual_unit and not required_unit:
        # Unitless numeric values are ambiguous: a missing unit must not turn
        # an electrical/mechanical quantity into a dimensionless PASS.
        if (
            requirement.get("operator") == "=="
            and isinstance(value, str)
            and isinstance(requirement.get("value"), str)
        ):
            actual = value
            expected = requirement["value"]
        else:
            return {
                **base,
                "status": "HOLD",
                "actual_value": value,
                "actual_unit": None,
                "reason": (
                    "No hay unidades declaradas. Una comparación numérica sin "
                    "unidad puede ocultar dimensiones incompatibles; use unidades "
                    "explícitas o una igualdad categórica de texto."
                ),
            }

    operator = requirement.get("operator")
    passed = {
        ">=": actual >= expected,
        "<=": actual <= expected,
        ">": actual > expected,
        "<": actual < expected,
        "==": actual == expected,
    }.get(operator)
    if passed is None:
        return {**base, "status": "HOLD", "actual_value": value,
                "reason": "Operador de comparación no reconocido."}

    verification = attribute.get("verification_status", "UNKNOWN")
    if verification not in VERIFIED_STATES:
        return {**base, "status": "HOLD", "actual_value": value,
                "reason": "El valor existe, pero todavía no está verificado; no puede cerrar un requisito crítico."}

    return {
        **base,
        "status": "PASS" if passed else "FAIL",
        "actual_value": value,
        "actual_unit": actual_unit,
        "converted_value": actual,
        "comparison_unit": required_unit or actual_unit,
        "reason": "Cumple el requisito." if passed else "Incumple el requisito.",
    }
