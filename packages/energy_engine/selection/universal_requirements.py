from __future__ import annotations

from typing import Any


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

    actual_unit = attribute.get("unit")
    required_unit = requirement.get("unit")
    if (actual_unit or required_unit) and (
        not actual_unit or not required_unit
        or str(actual_unit).strip().casefold() != str(required_unit).strip().casefold()
    ):
        return {
            **base, "status": "HOLD", "actual_value": attribute.get("value"),
            "actual_unit": actual_unit,
            "reason": "Las unidades no coinciden o faltan; no se aplica una conversión implícita.",
        }

    value = attribute.get("value")
    try:
        actual = float(value)
        expected = float(requirement["value"])
    except (TypeError, ValueError, KeyError):
        if requirement.get("operator") == "==" and str(value) == str(requirement.get("value")):
            passed = True
        else:
            return {**base, "status": "HOLD", "actual_value": value,
                    "reason": "No se puede comparar el atributo como magnitud numérica."}
    else:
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
    if verification not in {"OEM_VERIFIED", "VERIFIED_FROM_SOURCE", "MEASURED", "VERIFIED_EXPERIMENTALLY"}:
        return {**base, "status": "HOLD", "actual_value": value,
                "reason": "El valor existe, pero todavía no está verificado; no puede cerrar un requisito crítico."}
    return {
        **base,
        "status": "PASS" if passed else "FAIL",
        "actual_value": value,
        "reason": "Cumple el requisito." if passed else "Incumple el requisito.",
    }
