from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

from energy_engine.catalog.registry import get_formulas

_REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
_CATALOG_PATH = _REPOSITORY_ROOT / "data" / "catalogs" / "solar_variable_catalog.json"
_VERIFIED_STATES = {
    "VERIFIED_FROM_SOURCE",
    "OEM_VERIFIED",
    "VERIFIED_EXPERIMENTALLY",
    "MEASURED",
}


@lru_cache(maxsize=1)
def _catalog() -> dict[str, Any]:
    with _CATALOG_PATH.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def get_solar_variables() -> list[dict[str, Any]]:
    return list(_catalog().get("variables", []))


def get_solar_variable(variable_id: str) -> dict[str, Any] | None:
    return next((item for item in get_solar_variables() if item.get("id") == variable_id), None)


def get_variables_for_equation(equation_id: str) -> list[dict[str, Any]]:
    return [
        item for item in get_solar_variables()
        if equation_id in item.get("equation_refs", [])
    ]


def filter_datasheet_candidates(
    candidates: list[dict[str, Any]],
    component_type_id: str | None = None,
) -> list[dict[str, Any]]:
    """Keep only candidates that feed a registered solar equation.

    Returned values remain candidates. This function never verifies or assigns them.
    """
    registry = {item["id"]: item for item in get_solar_variables()}
    result: list[dict[str, Any]] = []
    for candidate in candidates:
        variable_id = candidate.get("attribute_id")
        definition = registry.get(variable_id)
        if not definition or not definition.get("extract_from_datasheet"):
            continue
        component_types = definition.get("component_types", [])
        if component_type_id and component_types and component_type_id not in component_types:
            continue
        item = dict(candidate)
        item["candidate_usage"] = definition.get("resolution_policy", "REQUIRES_REVIEW")
        item["equation_refs"] = list(definition.get("equation_refs", []))
        result.append(item)
    return result


def validate_solar_variable_catalog() -> list[str]:
    """Check that every formula input has a source policy and valid reverse references."""
    issues: list[str] = []
    variables = get_solar_variables()
    by_id = {item.get("id"): item for item in variables}
    formulas = get_formulas()
    formula_ids = {item.get("id") for item in formulas}

    if len(by_id) != len(variables):
        issues.append("Duplicate solar variable IDs.")

    for formula in formulas:
        equation_id = formula["id"]
        for variable_id in formula.get("inputs", []):
            definition = by_id.get(variable_id)
            if definition is None:
                issues.append(f"{equation_id}: missing variable source policy for {variable_id}.")
            elif equation_id not in definition.get("equation_refs", []):
                issues.append(f"{variable_id}: missing reverse equation reference {equation_id}.")

    for definition in variables:
        for equation_id in definition.get("equation_refs", []):
            if equation_id not in formula_ids:
                issues.append(f"{definition.get('id')}: unknown equation reference {equation_id}.")
        if definition.get("source_role") == "project_design_choice" and definition.get("extract_from_datasheet"):
            issues.append(f"{definition.get('id')}: project design choice cannot be auto-extracted.")
    return issues


def _attribute_index(component_attributes: list[dict[str, Any]] | dict[str, Any]) -> dict[str, dict[str, Any]]:
    if isinstance(component_attributes, dict):
        result: dict[str, dict[str, Any]] = {}
        for key, value in component_attributes.items():
            if isinstance(value, dict):
                result[key] = value
            else:
                result[key] = {"value": value}
        return result
    result = {}
    for item in component_attributes:
        key = item.get("attribute_id") or item.get("name") or item.get("id")
        if key:
            result[str(key)] = item
    return result


def resolve_equation_inputs(
    equation_id: str,
    *,
    design_inputs: dict[str, Any] | None = None,
    component_attributes: list[dict[str, Any]] | dict[str, Any] | None = None,
    site_conditions: dict[str, Any] | None = None,
    measurements: dict[str, Any] | None = None,
    derived_values: dict[str, Any] | None = None,
    scenario_values: dict[str, Any] | None = None,
    normative_values: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Resolve equation inputs without confusing project choices and OEM parameters.

    Datasheet candidates that are not verified remain HOLD. Design choices are
    resolved only from the project configuration; a datasheet cannot fill them.
    """
    formulas = {item["id"]: item for item in get_formulas()}
    formula = formulas.get(equation_id)
    if formula is None:
        raise KeyError(f"Unknown solar equation: {equation_id}")

    design = design_inputs or {}
    attributes = _attribute_index(component_attributes or [])
    site = site_conditions or {}
    measured = measurements or {}
    derived = derived_values or {}
    scenario = scenario_values or {}
    normative = normative_values or {}
    measured_or_derived = dict(derived)
    measured_or_derived.update(measured)

    role_to_source = {
        "project_design_choice": design,
        "site_design_condition": design,
        "project_design_assumption": design,
        "project_design_input": design,
        "project_design_limit_with_oem_ceiling": design,
        "design_operating_condition": design,
        "operating_condition": scenario or site,
        "site_condition": site,
        "measured_state": measured,
        "measured_or_derived": measured_or_derived,
        "measured_or_calculated_operating_value": measured,
        "derived_or_oem_crosscheck": derived,
        "derived_or_measured_energy": derived,
        "forecast_output": scenario,
        "forecast_configuration": design,
        "project_cost_input": design,
        "project_financial_assumption": design,
    }
    output: dict[str, Any] = {}
    missing: list[str] = []
    unverified: list[str] = []
    failed: list[str] = []

    for variable_id in formula.get("inputs", []):
        definition = get_solar_variable(variable_id)
        if definition is None:
            missing.append(variable_id)
            output[variable_id] = {"status": "HOLD", "reason": "Variable sin política de origen."}
            continue

        role = definition["source_role"]
        if role == "normative_factor" or role == "normative_table_value":
            item = normative.get(variable_id)
            required = definition.get("required_provenance", [])
            if not isinstance(item, dict) or item.get("value") is None:
                output[variable_id] = {
                    "status": "HOLD",
                    "source_role": role,
                    "reason": "Falta el valor normativo y su referencia exacta.",
                }
                missing.append(variable_id)
                continue
            missing_metadata = [key for key in required if not item.get(key)]
            if missing_metadata or item.get("verification_status") != "VERIFIED_NORMATIVE_SOURCE":
                output[variable_id] = {
                    "status": "HOLD",
                    "source_role": role,
                    "value": item.get("value"),
                    "missing_normative_metadata": missing_metadata,
                    "verification_status": item.get("verification_status"),
                    "reason": "El factor/valor normativo requiere jurisdicción, edición, cláusula/tabla, documento, página y verificación.",
                }
                unverified.append(variable_id)
                continue
            output[variable_id] = {
                "status": "READY",
                "source_role": role,
                "value": item.get("value"),
                "unit": item.get("unit") or definition.get("unit"),
                "provenance": {key: item.get(key) for key in required},
                "verification_status": item.get("verification_status"),
            }
            continue

        if role == "calculated_output":
            item = derived.get(variable_id)
            measurement_alias = "cell_temperature_measured_c" if variable_id == "cell_temperature_c" else None
            if item is None and measurement_alias:
                item = measured.get(measurement_alias)
            if item is None:
                output[variable_id] = {
                    "status": "HOLD",
                    "source_role": role,
                    "reason": "Falta el valor calculado por ecuación previa o la medición alternativa permitida.",
                }
                missing.append(variable_id)
                continue
            output[variable_id] = {
                "status": "READY",
                "source_role": role,
                "value": item.get("value") if isinstance(item, dict) else item,
                "unit": item.get("unit") if isinstance(item, dict) else definition.get("unit"),
                "provenance": item.get("provenance") if isinstance(item, dict) else "PRIOR_EQUATION_OR_MEASUREMENT",
            }
            continue

        if role == "project_design_limit_with_oem_ceiling":
            chosen = design.get(variable_id)
            limit_ids = definition.get("oem_limit_attribute_ids") or [
                definition.get("oem_limit_attribute_id") or variable_id
            ]
            try:
                chosen_number = float(chosen)
                chosen_is_valid = math.isfinite(chosen_number)
            except (TypeError, ValueError):
                chosen_number = None
                chosen_is_valid = False
            if not chosen_is_valid:
                output[variable_id] = {
                    "status": "HOLD",
                    "source_role": role,
                    "required_oem_limit_attributes": limit_ids,
                    "reason": "Falta un valor numérico válido elegido por el diseñador.",
                }
                missing.append(variable_id)
                continue

            limit_values = []
            missing_limits = []
            unverified_limits = []
            for limit_id in limit_ids:
                item = attributes.get(limit_id)
                if item is None or item.get("value") is None:
                    missing_limits.append(limit_id)
                    continue
                verification = item.get("verification_status", "UNVERIFIED_CANDIDATE")
                try:
                    limit_number = float(item["value"])
                    limit_is_valid = math.isfinite(limit_number)
                except (TypeError, ValueError):
                    limit_number = None
                    limit_is_valid = False
                if verification not in _VERIFIED_STATES or not limit_is_valid:
                    unverified_limits.append({
                        "attribute_id": limit_id,
                        "verification_status": verification,
                        "candidate_value": item.get("value"),
                        "reason": "Non-numeric OEM limit." if not limit_is_valid else "OEM limit is not verified.",
                    })
                    continue
                limit_values.append({
                    "attribute_id": limit_id,
                    "value": limit_number,
                    "unit": item.get("unit") or definition.get("unit"),
                    "verification_status": verification,
                    "provenance": item.get("provenance") or item.get("source_reference"),
                    "condition": item.get("condition"),
                })

            if missing_limits or unverified_limits:
                output[variable_id] = {
                    "status": "HOLD",
                    "source_role": role,
                    "value": chosen_number,
                    "missing_oem_limits": missing_limits,
                    "unverified_oem_limits": unverified_limits,
                    "reason": (
                        "Faltan límites OEM requeridos o su evidencia no está verificada; "
                        "no se puede validar el setpoint de diseño."
                    ),
                }
                missing.extend(missing_limits)
                unverified.extend(
                    item["attribute_id"] for item in unverified_limits
                )
                continue

            limiting_value = min(item["value"] for item in limit_values)
            status = "READY" if chosen_number <= limiting_value else "FAIL"
            output[variable_id] = {
                "status": status,
                "source_role": role,
                "value": chosen_number,
                "oem_limit": limiting_value,
                "oem_limits": limit_values,
                "unit": definition.get("unit"),
                "provenance": "USER_DESIGN_BOUNDED_BY_ALL_VERIFIED_OEM_LIMITS",
            }
            if status == "FAIL":
                failed.append(variable_id)
            continue

        if role == "design_selection_with_datasheet_candidates":
            chosen = design.get(variable_id)
            if chosen is None:
                output[variable_id] = {
                    "status": "HOLD",
                    "source_role": role,
                    "reason": "El diseñador debe seleccionar la sección del conductor; un valor extraído no se aplica automáticamente.",
                }
                missing.append(variable_id)
                continue
            candidate = attributes.get(variable_id)
            output[variable_id] = {
                "status": "READY",
                "source_role": role,
                "value": chosen,
                "unit": definition.get("unit"),
                "datasheet_candidate": candidate.get("value") if candidate else None,
                "candidate_verification_status": candidate.get("verification_status") if candidate else None,
                "provenance": "USER_SELECTED_DESIGN_VALUE",
            }
            continue

        if role == "derived_or_oem_crosscheck":
            calculated = derived.get(variable_id)
            oem_reference = attributes.get(variable_id)
            if calculated is not None:
                output[variable_id] = {
                    "status": "READY",
                    "source_role": role,
                    "value": calculated.get("value") if isinstance(calculated, dict) else calculated,
                    "unit": calculated.get("unit") if isinstance(calculated, dict) else definition.get("unit"),
                    "oem_crosscheck": oem_reference.get("value") if oem_reference else None,
                    "provenance": "DERIVED_BY_PRECEDING_EQUATION",
                }
                continue
            if oem_reference is not None and oem_reference.get("value") is not None:
                verification = oem_reference.get("verification_status", "UNVERIFIED_CANDIDATE")
                if verification in _VERIFIED_STATES:
                    output[variable_id] = {
                        "status": "READY",
                        "source_role": role,
                        "value": oem_reference.get("value"),
                        "unit": oem_reference.get("unit"),
                        "verification_status": verification,
                        "provenance": oem_reference.get("provenance") or oem_reference.get("source_reference"),
                        "note": "OEM reference used because the preceding derived value was not supplied.",
                    }
                    continue
                output[variable_id] = {
                    "status": "HOLD",
                    "source_role": role,
                    "value": oem_reference.get("value"),
                    "verification_status": verification,
                    "reason": "La referencia OEM existe, pero no está verificada.",
                }
                unverified.append(variable_id)
                continue
            output[variable_id] = {
                "status": "HOLD",
                "source_role": role,
                "reason": "Falta el valor derivado y tampoco existe referencia OEM verificada.",
            }
            missing.append(variable_id)
            continue

        if role == "derived_or_measured_energy":
            item = derived.get(variable_id)
            if item is None:
                item = measurements.get(variable_id)
            if item is None:
                output[variable_id] = {
                    "status": "HOLD",
                    "source_role": role,
                    "reason": "Falta la energía anual calculada o medida con frontera energética definida.",
                }
                missing.append(variable_id)
                continue
            if isinstance(item, dict):
                output[variable_id] = {
                    "status": "READY",
                    "source_role": role,
                    "value": item.get("value"),
                    "unit": item.get("unit") or definition.get("unit"),
                    "provenance": item.get("provenance"),
                }
            else:
                output[variable_id] = {
                    "status": "READY",
                    "source_role": role,
                    "value": item,
                    "unit": definition.get("unit"),
                    "provenance": "DERIVED_OR_MEASURED_ENERGY",
                }
            continue

        if role == "datasheet_or_project_assumption":
            candidate = attributes.get(variable_id)
            if candidate and candidate.get("value") is not None:
                verification = candidate.get("verification_status", "UNVERIFIED_CANDIDATE")
                if verification in _VERIFIED_STATES:
                    output[variable_id] = {
                        "status": "READY",
                        "source_role": role,
                        "value": candidate.get("value"),
                        "unit": candidate.get("unit"),
                        "verification_status": verification,
                        "provenance": candidate.get("provenance"),
                    }
                    continue
                output[variable_id] = {
                    "status": "HOLD",
                    "source_role": role,
                    "value": candidate.get("value"),
                    "verification_status": verification,
                    "reason": "El dato OEM candidato requiere verificación o sustitución por un supuesto de proyecto explícito.",
                }
                unverified.append(variable_id)
                continue
            item = design.get(variable_id)
            if item is None:
                output[variable_id] = {
                    "status": "HOLD",
                    "source_role": role,
                    "reason": "Falta el dato OEM verificado o el supuesto explícito de proyecto.",
                }
                missing.append(variable_id)
                continue
            output[variable_id] = {
                "status": "READY",
                "source_role": role,
                "value": item.get("value") if isinstance(item, dict) else item,
                "unit": item.get("unit") if isinstance(item, dict) else definition.get("unit"),
                "provenance": item.get("provenance") if isinstance(item, dict) else "USER_PROJECT_ASSUMPTION",
            }
            continue

        if role in {
            "datasheet_parameter",
            "datasheet_operating_curve",
            "datasheet_or_load_operating_data",
            "datasheet_parameter_or_test",
            "material_reference_or_cable_datasheet",
            "datasheet_or_system_rating",
            "datasheet_or_system_configuration",
        }:
            item = attributes.get(variable_id)
            absolute_coefficient_sources = {
                "temperature_coefficient_voc_per_k": ("temperature_coefficient_voc_absolute_v_per_k", "voc_v"),
                "temperature_coefficient_isc_per_k": ("temperature_coefficient_isc_absolute_a_per_k", "isc_a"),
                "temperature_coefficient_pmax_per_k": ("temperature_coefficient_pmax_absolute_w_per_k", "maximum_power_w"),
                "temperature_coefficient_vmp_per_k": ("temperature_coefficient_vmp_absolute_v_per_k", "vmp_v"),
            }
            if (item is None or item.get("value") is None) and variable_id in absolute_coefficient_sources:
                absolute_id, reference_id = absolute_coefficient_sources[variable_id]
                absolute_item = attributes.get(absolute_id)
                reference_item = attributes.get(reference_id)
                if absolute_item is not None and absolute_item.get("value") is not None:
                    absolute_verification = absolute_item.get("verification_status", "UNVERIFIED_CANDIDATE")
                    reference_verification = (
                        reference_item.get("verification_status", "UNVERIFIED_CANDIDATE")
                        if reference_item is not None else "UNKNOWN"
                    )
                    if absolute_verification not in _VERIFIED_STATES or reference_verification not in _VERIFIED_STATES:
                        output[variable_id] = {
                            "status": "HOLD",
                            "source_role": role,
                            "value": absolute_item.get("value"),
                            "unit": absolute_item.get("unit"),
                            "verification_status": absolute_verification,
                            "reason": "El coeficiente OEM absoluto o su referencia STC no está verificado.",
                        }
                        unverified.append(variable_id)
                        continue
                    from energy_engine.physics.pv.solar_equations import normalize_pv_temperature_coefficient
                    try:
                        relative_value = normalize_pv_temperature_coefficient(
                            float(absolute_item["value"]),
                            str(absolute_item.get("unit") or ""),
                            reference_value=float(reference_item["value"]),
                        )
                    except (TypeError, ValueError) as exc:
                        output[variable_id] = {
                            "status": "HOLD",
                            "source_role": role,
                            "value": absolute_item.get("value"),
                            "unit": absolute_item.get("unit"),
                            "reason": f"No se pudo normalizar el coeficiente OEM absoluto: {exc}",
                        }
                        unverified.append(variable_id)
                        continue
                    output[variable_id] = {
                        "status": "READY",
                        "source_role": role,
                        "value": relative_value,
                        "unit": "1/K",
                        "source_value": absolute_item.get("value"),
                        "source_unit": absolute_item.get("unit"),
                        "reference_attribute": reference_id,
                        "reference_value": reference_item.get("value"),
                        "verification_status": "VERIFIED_FROM_SOURCE",
                        "provenance": {
                            "coefficient": absolute_item.get("provenance") or absolute_item.get("source_reference"),
                            "reference": reference_item.get("provenance") or reference_item.get("source_reference"),
                        },
                    }
                    continue
            if item is None or item.get("value") is None:
                output[variable_id] = {
                    "status": "HOLD",
                    "source_role": role,
                    "reason": "No existe un valor atribuido al componente seleccionado.",
                }
                missing.append(variable_id)
                continue
            verification = item.get("verification_status", "UNVERIFIED_CANDIDATE")
            if verification not in _VERIFIED_STATES:
                output[variable_id] = {
                    "status": "HOLD",
                    "source_role": role,
                    "value": item.get("value"),
                    "unit": item.get("unit"),
                    "verification_status": verification,
                    "reason": "El valor extraído/manual no está verificado contra la fuente del componente.",
                }
                unverified.append(variable_id)
                continue
            output[variable_id] = {
                "status": "READY",
                "source_role": role,
                "value": item.get("value"),
                "unit": item.get("unit"),
                "verification_status": verification,
                "provenance": item.get("provenance") or item.get("source_reference"),
            }
            continue

        source = role_to_source.get(role)
        item = source.get(variable_id) if source is not None else None
        if isinstance(item, dict):
            value = item.get("value")
            unit = item.get("unit")
            provenance = item.get("provenance") or item.get("source")
        else:
            value = item
            unit = definition.get("unit")
            provenance = "PROJECT_OR_SCENARIO_INPUT" if item is not None else None

        if value is None:
            output[variable_id] = {
                "status": "HOLD",
                "source_role": role,
                "reason": f"Falta la variable en su origen requerido ({role}).",
            }
            missing.append(variable_id)
            continue

        output[variable_id] = {
            "status": "READY",
            "source_role": role,
            "value": value,
            "unit": unit,
            "provenance": provenance,
        }

    return {
        "equation_id": equation_id,
        "status": "FAIL" if failed else ("READY" if not missing and not unverified else "HOLD"),
        "inputs": output,
        "missing": missing,
        "unverified": unverified,
        "failed": failed,
    }
