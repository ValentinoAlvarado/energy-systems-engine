from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
CATALOG_DIR = REPOSITORY_ROOT / "data" / "catalogs"


def _load_json(filename: str) -> dict[str, Any]:
    path = CATALOG_DIR / filename
    if not path.is_file():
        raise FileNotFoundError(f"Catalog file not found: {path}")
    with path.open("r", encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict):
        raise ValueError(f"Catalog root must be a JSON object: {filename}")
    return data


@lru_cache(maxsize=1)
def _component_catalog() -> dict[str, Any]:
    return _load_json("component_registry.json")


@lru_cache(maxsize=1)
def _attribute_catalog() -> dict[str, Any]:
    return _load_json("attribute_catalog.json")


@lru_cache(maxsize=1)
def _formula_catalog() -> dict[str, Any]:
    return _load_json("formula_catalog.json")


def get_component_types(family: str | None = None) -> list[dict[str, Any]]:
    component_types = list(_component_catalog().get("component_types", []))
    if family is not None:
        component_types = [
            item for item in component_types if item.get("family") == family
        ]
    return component_types


def get_component_type(component_type_id: str) -> dict[str, Any] | None:
    return next(
        (
            item
            for item in get_component_types()
            if item.get("id") == component_type_id
        ),
        None,
    )


def get_attributes() -> list[dict[str, Any]]:
    return list(_attribute_catalog().get("attributes", []))


def get_attribute(attribute_id: str) -> dict[str, Any] | None:
    return next(
        (
            item
            for item in get_attributes()
            if item.get("id") == attribute_id
            or attribute_id in item.get("aliases", [])
        ),
        None,
    )


def get_component_attributes(component_type_id: str) -> list[dict[str, Any]]:
    component_type = get_component_type(component_type_id)
    if component_type is None:
        raise KeyError(f"Unknown component type: {component_type_id}")

    attribute_map = {item["id"]: item for item in get_attributes()}
    missing = [
        attribute_id
        for attribute_id in component_type.get("attribute_ids", [])
        if attribute_id not in attribute_map
    ]
    if missing:
        raise ValueError(
            f"Component type {component_type_id} references unknown attributes: "
            + ", ".join(missing)
        )
    return [
        attribute_map[attribute_id]
        for attribute_id in component_type.get("attribute_ids", [])
    ]


def get_formulas() -> list[dict[str, Any]]:
    return list(_formula_catalog().get("formulas", []))


def get_formula(formula_id: str) -> dict[str, Any] | None:
    return next(
        (item for item in get_formulas() if item.get("id") == formula_id),
        None,
    )


def get_formulas_for_component(component_type_id: str) -> list[dict[str, Any]]:
    return [
        item
        for item in get_formulas()
        if component_type_id in item.get("components", [])
    ]


def validate_catalogs() -> list[str]:
    """Return catalog consistency issues; an empty list means references resolve."""
    issues: list[str] = []
    components = get_component_types()
    attributes = get_attributes()
    formulas = get_formulas()

    component_ids = [item.get("id") for item in components]
    attribute_ids = [item.get("id") for item in attributes]
    formula_ids = [item.get("id") for item in formulas]

    if len(component_ids) != len(set(component_ids)):
        issues.append("Duplicate component type IDs.")
    if len(attribute_ids) != len(set(attribute_ids)):
        issues.append("Duplicate attribute IDs.")
    if len(formula_ids) != len(set(formula_ids)):
        issues.append("Duplicate formula IDs.")

    attribute_map = {item.get("id"): item for item in attributes}
    component_id_set = set(component_ids)
    formula_id_set = set(formula_ids)
    for component in components:
        for attribute_id in component.get("attribute_ids", []):
            if attribute_id not in attribute_map:
                issues.append(
                    f"{component.get('id')}: unknown attribute {attribute_id}."
                )

    for formula in formulas:
        formula_id = formula.get("id", "<unknown>")
        for attribute_id in formula.get("inputs", []):
            if attribute_id not in attribute_map:
                issues.append(
                    f"{formula_id}: unknown input attribute {attribute_id}."
                )
        output_id = formula.get("output")
        if output_id not in attribute_map:
            issues.append(f"{formula_id}: unknown output attribute {output_id}.")
        for component_id in formula.get("components", []):
            if component_id not in component_id_set:
                issues.append(
                    f"{formula_id}: unknown component type {component_id}."
                )
        if not formula.get("components"):
            issues.append(f"{formula_id}: no component association defined.")

    for attribute in attributes:
        for formula_id in attribute.get("formula_refs", []):
            if formula_id not in formula_id_set:
                issues.append(
                    f"{attribute.get('id')}: unknown formula reference {formula_id}."
                )

    return issues
