from __future__ import annotations

import math
from typing import Any


_VALID_OPERATORS = {"==", "!=", ">=", "<=", ">", "<", "between", "in", "not_in"}


def _finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def _attribute_records(candidate: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return canonical attributes as records without guessing names or units."""
    raw = candidate.get("canonical_attributes")
    if not isinstance(raw, dict) or not raw:
        raw = candidate.get("attributes") or {}

    records: dict[str, dict[str, Any]] = {}
    if isinstance(raw, dict):
        for name, value in raw.items():
            if isinstance(value, dict):
                records[str(name)] = dict(value)
            else:
                records[str(name)] = {"value": value}
    elif isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            name = item.get("attribute_id") or item.get("name") or item.get("id")
            if not name:
                continue
            records[str(name)] = dict(item)
    return records


def evaluate_candidate_constraints(
    candidate: dict[str, Any],
    constraints: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Evaluate candidate attributes using exact canonical units.

    Results are deliberately preliminary: CANDIDATE_PASS is not OEM verification.
    Missing attributes, ambiguous units, invalid numbers and unsupported operators
    remain HOLD. A demonstrated violation produces CANDIDATE_FAIL.
    """
    attributes = _attribute_records(candidate)
    checks: list[dict[str, Any]] = []

    for name, rule in constraints.items():
        rule = rule if isinstance(rule, dict) else {}
        actual_record = attributes.get(name)
        actual = actual_record.get("value") if actual_record else None
        operator = str(rule.get("operator") or ">=").strip()
        expected_unit = str(rule.get("unit") or "").strip()
        actual_unit = str(
            (actual_record or {}).get("unit")
            or (actual_record or {}).get("unit_si")
            or ""
        ).strip()

        check: dict[str, Any] = {
            "attribute": name,
            "operator": operator,
            "actual": actual,
            "actual_unit": actual_unit or None,
            "required_unit": expected_unit or None,
            "verification_status": (actual_record or {}).get(
                "verification_status", "UNKNOWN"
            ),
            "source_variable": rule.get("source_variable"),
        }

        if operator not in _VALID_OPERATORS:
            check.update(
                status="HOLD",
                reason=f"Operador no implementado para selección: {operator}.",
            )
            checks.append(check)
            continue

        if actual is None:
            check.update(
                status="HOLD",
                required=rule.get("value"),
                reason="Falta el atributo del candidato; debe revisarse la ficha OEM.",
            )
            checks.append(check)
            continue

        if not expected_unit or actual_unit.casefold() != expected_unit.casefold():
            check.update(
                status="HOLD",
                required=rule.get("value"),
                reason=(
                    "La unidad canónica requerida no está definida o no coincide "
                    "con la unidad del candidato; no se compara sin conversión."
                ),
            )
            checks.append(check)
            continue

        actual_numeric = _finite_number(actual)
        required_numeric = _finite_number(rule.get("value"))
        passed: bool | None = None

        if operator == "between":
            lower = _finite_number(rule.get("lower"))
            upper = _finite_number(rule.get("upper"))
            if actual_numeric is not None and lower is not None and upper is not None and lower <= upper:
                passed = lower <= actual_numeric <= upper
                check.update(lower=lower, upper=upper)
            else:
                check["reason"] = (
                    "El intervalo requiere valor numérico finito y límites lower/upper válidos."
                )
        elif operator in {"in", "not_in"}:
            allowed = rule.get("values")
            if isinstance(allowed, list) and allowed:
                passed = actual in allowed
                if operator == "not_in":
                    passed = not passed
                check["values"] = allowed
            else:
                check["reason"] = "La regla requiere una lista no vacía en 'values'."
        elif actual_numeric is not None:
            if required_numeric is not None:
                operations = {
                    "==": actual_numeric == required_numeric,
                    "!=": actual_numeric != required_numeric,
                    ">=": actual_numeric >= required_numeric,
                    "<=": actual_numeric <= required_numeric,
                    ">": actual_numeric > required_numeric,
                    "<": actual_numeric < required_numeric,
                }
                passed = operations.get(operator)
                check["actual"] = actual_numeric
                check["required"] = required_numeric
            else:
                check["reason"] = "El límite debe ser un valor numérico finito."
        elif operator in {"==", "!="}:
            equal = str(actual).strip().casefold() == str(rule.get("value")).strip().casefold()
            passed = equal if operator == "==" else not equal
            check["required"] = rule.get("value")
        else:
            check["reason"] = (
                "El atributo no es numérico; solo se admite comparación categórica exacta."
            )

        if passed is None:
            check.setdefault(
                "reason",
                "No hay evidencia suficiente para evaluar esta restricción.",
            )
            check["status"] = "HOLD"
        else:
            check["status"] = "CANDIDATE_PASS" if passed else "CANDIDATE_FAIL"
            check["reason"] = (
                "Filtro paramétrico preliminar satisfecho; requiere verificación OEM."
                if passed
                else "El atributo incumple el límite paramétrico derivado."
            )
        checks.append(check)

    if not checks:
        return {
            "status": "HOLD",
            "checks": [],
            "reason": (
                "No hay restricciones paramétricas calculables; "
                "no se puede afirmar compatibilidad."
            ),
        }

    statuses = {item["status"] for item in checks}
    overall = (
        "CANDIDATE_FAIL"
        if "CANDIDATE_FAIL" in statuses
        else "HOLD"
        if "HOLD" in statuses
        else "CANDIDATE_PASS"
    )
    return {"status": overall, "checks": checks}


def evaluate_component_candidate(
    component: dict[str, Any],
    constraints: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Apply the same preliminary evaluator to locally registered components."""
    return evaluate_candidate_constraints(component, constraints)
