from __future__ import annotations

import json
import math
import os
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Callable
from time import monotonic

from pint import UnitRegistry

from energy_engine.catalog.registry import get_attributes


class SupplierSearchError(RuntimeError):
    """Supplier API failure with a safe, user-facing diagnostic."""


@dataclass(frozen=True)
class SupplierCredentials:
    mouser_api_key: str | None = None
    nexar_client_id: str | None = None
    nexar_client_secret: str | None = None
    digikey_client_id: str | None = None
    digikey_client_secret: str | None = None

    @classmethod
    def from_environment(cls) -> "SupplierCredentials":
        return cls(
            mouser_api_key=os.getenv("MOUSER_API_KEY"),
            nexar_client_id=os.getenv("NEXAR_CLIENT_ID"),
            nexar_client_secret=os.getenv("NEXAR_CLIENT_SECRET"),
            digikey_client_id=os.getenv("DIGIKEY_CLIENT_ID"),
            digikey_client_secret=os.getenv("DIGIKEY_CLIENT_SECRET"),
        )


def _request_json(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    payload: dict[str, Any] | None = None,
    timeout: float = 20.0,
    opener: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request_headers = {"Accept": "application/json"}
    if body is not None:
        request_headers["Content-Type"] = "application/json"
    request_headers.update(headers or {})
    request = urllib.request.Request(
        url,
        data=body,
        headers=request_headers,
        method=method,
    )
    open_request = opener or urllib.request.urlopen
    try:
        with open_request(request, timeout=timeout) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read(1200).decode("utf-8", errors="replace")
        raise SupplierSearchError(
            f"Proveedor respondió HTTP {exc.code}: {detail}"
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SupplierSearchError(f"No se pudo conectar con el proveedor: {exc}") from exc

    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SupplierSearchError("El proveedor devolvió una respuesta no JSON válida.") from exc
    if not isinstance(parsed, dict):
        raise SupplierSearchError("El proveedor devolvió una estructura JSON inesperada.")
    return parsed


def _retrieved_at_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _as_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _normalise_attribute_name(value: str) -> str:
    ascii_value = unicodedata.normalize("NFKD", value.casefold())
    ascii_value = "".join(char for char in ascii_value if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", ascii_value).strip()


_PROVIDER_ATTRIBUTE_ALIASES = {
    "maximum input voltage": "dc_input_voltage_max_v",
    "max input voltage": "dc_input_voltage_max_v",
    "minimum input voltage": "dc_input_voltage_min_v",
    "min input voltage": "dc_input_voltage_min_v",
    "maximum output current": "dc_output_current_max_a",
    "max output current": "dc_output_current_max_a",
    "output current": "dc_output_current_max_a",
    "maximum pv input voltage": "pv_input_voltage_max_v",
    "max pv input voltage": "pv_input_voltage_max_v",
    "maximum pv input current": "pv_input_current_max_a",
    "max pv input current": "pv_input_current_max_a",
    "maximum charge current": "charge_current_max_a",
    "max charge current": "charge_current_max_a",
    "surge power": "surge_power_w",
    "peak power": "surge_power_w",
}


def _attribute_name_index() -> dict[str, dict[str, Any]]:
    candidates: dict[str, list[dict[str, Any]]] = {}
    for definition in get_attributes():
        names = [
            str(definition.get("id") or ""),
            str(definition.get("label") or ""),
            *[str(alias) for alias in definition.get("aliases", [])],
        ]
        for name in names:
            normalized = _normalise_attribute_name(name)
            if normalized:
                candidates.setdefault(normalized, []).append(definition)

    index: dict[str, dict[str, Any]] = {}
    for name, definitions in candidates.items():
        unique = {item["id"]: item for item in definitions if item.get("id")}
        if len(unique) == 1:
            index[name] = next(iter(unique.values()))
    return index


@lru_cache(maxsize=1)
def _unit_registry() -> UnitRegistry:
    return UnitRegistry(autoconvert_offset_to_baseunit=True)


def _pint_unit(unit: str) -> str | None:
    raw = unit.strip().casefold()
    aliases = {
        "v": "volt",
        "vac": "volt",
        "vdc": "volt",
        "vrms": "volt",
        "mv": "millivolt",
        "kv": "kilovolt",
        "a": "ampere",
        "ma": "milliampere",
        "ka": "kiloampere",
        "w": "watt",
        "mw": "milliwatt",
        "kw": "kilowatt",
        "va": "volt_ampere",
        "ah": "ampere_hour",
        "mah": "milliampere_hour",
        "wh": "watt_hour",
        "kwh": "kilowatt_hour",
        "hz": "hertz",
        "khz": "kilohertz",
        "mbit/s": "megabit / second",
        "kbit/s": "kilobit / second",
        "bit/s": "bit / second",
        "bps": "bit / second",
        "pf": "picofarad",
        "s": "second",
        "ms": "millisecond",
        "kg": "kilogram",
        "g": "gram",
        "m": "meter",
        "mm": "millimeter",
        "m2": "meter ** 2",
        "m²": "meter ** 2",
        "mm2": "millimeter ** 2",
        "mm²": "millimeter ** 2",
        "°c": "degC",
        "celsius": "degC",
        "%": "percent",
        "1/k": "1 / kelvin",
        "k^-1": "1 / kelvin",
        "ohm": "ohm",
        "ω": "ohm",
        "ω/km": "ohm / kilometer",
        "ω·m": "ohm * meter",
        "ohm/km": "ohm / kilometer",
        "cycles": "dimensionless",
    }
    return aliases.get(raw, unit)


def _unit_hint_from_label(label: str) -> str | None:
    match = re.search(r"\(([^()]+)\)\s*$|\[([^\[\]]+)\]\s*$", label.strip())
    if not match:
        return None
    candidate = (match.group(1) or match.group(2) or "").strip()
    return candidate if _pint_unit(candidate) else None


def _parse_catalog_value(
    raw_value: Any,
    *,
    raw_label: str,
    target_unit: str,
) -> tuple[int | float | str | None, str | None, str | None]:
    if target_unit in {"—", "", "dimensionless"}:
        if raw_value is None:
            return None, None, "Valor vacío."
        return str(raw_value).strip(), target_unit or "—", None

    if isinstance(raw_value, bool) or raw_value is None:
        return None, None, "Valor ausente o booleano."
    if isinstance(raw_value, (int, float)):
        numeric = float(raw_value)
        source_unit = _unit_hint_from_label(raw_label)
        if source_unit is None:
            return None, None, "El proveedor no indicó unidad en el valor ni en la etiqueta."
    else:
        token = str(raw_value).strip()
        match = re.fullmatch(
            r"\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*([^\d].*?)?\s*",
            token,
        )
        if not match:
            return None, None, "Formato no escalar (rango, tolerancia o texto); requiere revisión."
        numeric = float(match.group(1))
        source_unit = (match.group(2) or "").strip() or _unit_hint_from_label(raw_label)
        if source_unit is None:
            return None, None, "El proveedor no indicó unidad en el valor ni en la etiqueta."

    source_unit_normalized = _pint_unit(source_unit)
    target_unit_normalized = _pint_unit(target_unit)
    try:
        ureg = _unit_registry()
        quantity = ureg.Quantity(numeric, source_unit_normalized)
        converted = quantity.to(target_unit_normalized).magnitude
    except Exception:
        return None, None, (
            f"No se pudo convertir la unidad de proveedor '{source_unit}' "
            f"a la unidad canónica '{target_unit}'."
        )
    if not isinstance(converted, (int, float)) or not math.isfinite(float(converted)):
        return None, None, "Conversión de unidad no finita."
    return float(converted), target_unit, None


def map_supplier_attributes_to_canonical(
    raw_attributes: dict[str, Any],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Map only exact catalogue IDs/labels/aliases; preserve all unmapped evidence."""
    name_index = _attribute_name_index()
    canonical: dict[str, dict[str, Any]] = {}
    unmapped: list[dict[str, Any]] = []

    ambiguous_ids: set[str] = set()
    definitions_by_id = {item["id"]: item for item in get_attributes() if item.get("id")}
    for raw_label, raw_value in raw_attributes.items():
        label_text = str(raw_label)
        label_without_unit = re.sub(
            r"\s*[\(\[][^\)\]]+[\)\]]\s*$", "", label_text
        )
        lookup_names = [
            _normalise_attribute_name(label_text),
            _normalise_attribute_name(label_without_unit),
        ]
        definition = next(
            (name_index[name] for name in lookup_names if name in name_index),
            None,
        )
        if definition is None:
            definition_id = next(
                (
                    _PROVIDER_ATTRIBUTE_ALIASES[name]
                    for name in lookup_names
                    if name in _PROVIDER_ATTRIBUTE_ALIASES
                ),
                None,
            )
            definition = definitions_by_id.get(definition_id) if definition_id else None
        if definition is None:
            unmapped.append({
                "raw_label": raw_label,
                "raw_value": raw_value,
                "reason": "Etiqueta no coincide con un ID, nombre o alias explícito del catálogo.",
            })
            continue

        attribute_id = str(definition["id"])
        if attribute_id in ambiguous_ids:
            unmapped.append({
                "raw_label": raw_label,
                "raw_value": raw_value,
                "reason": f"Parámetro duplicado o ambiguo para {attribute_id}; se bloquea la asignación.",
            })
            continue
        if attribute_id in canonical:
            canonical.pop(attribute_id, None)
            ambiguous_ids.add(attribute_id)
            unmapped.append({
                "raw_label": raw_label,
                "raw_value": raw_value,
                "reason": f"Parámetro duplicado o ambiguo para {attribute_id}; se bloquea la asignación.",
            })
            continue

        parsed, unit, error = _parse_catalog_value(
            raw_value,
            raw_label=str(raw_label),
            target_unit=str(definition.get("unit") or "—"),
        )
        canonical[attribute_id] = {
            "value": parsed,
            "unit": unit,
            "verification_status": "SUPPLIER_CATALOG_CANDIDATE" if error is None else "HOLD",
            "raw_label": str(raw_label),
            "raw_value": raw_value,
            "attribute_definition": attribute_id,
            "reason": error,
        }
        if error is not None:
            unmapped.append({
                "raw_label": raw_label,
                "raw_value": raw_value,
                "reason": error,
                "candidate_attribute_id": attribute_id,
            })

    return canonical, unmapped


def _mouser_prices(raw_prices: Any) -> list[dict[str, Any]]:
    prices: list[dict[str, Any]] = []
    for item in raw_prices or []:
        if not isinstance(item, dict):
            continue
        prices.append({
            "quantity": item.get("Quantity"),
            "price": item.get("Price"),
            "currency": item.get("Currency"),
        })
    return prices


def normalize_mouser_product(product: dict[str, Any], query: str) -> dict[str, Any]:
    raw_attributes = product.get("ProductAttributes") or []
    attributes: dict[str, Any] = {}
    for item in raw_attributes:
        if not isinstance(item, dict):
            continue
        name = _as_text(item.get("AttributeName"))
        value = _as_text(item.get("AttributeValue"))
        if name and value:
            attributes[name] = value

    canonical_attributes, unmapped_attributes = map_supplier_attributes_to_canonical(attributes)
    return {
        "provider": "Mouser",
        "retrieved_at_utc": _retrieved_at_utc(),
        "manufacturer": _as_text(product.get("Manufacturer")),
        "mpn": _as_text(product.get("ManufacturerPartNumber")),
        "distributor_part_number": _as_text(product.get("MouserPartNumber")),
        "description": _as_text(product.get("Description")),
        "category": _as_text(product.get("Category")),
        "datasheet_url": _as_text(product.get("DataSheetUrl")),
        "product_url": _as_text(product.get("ProductDetailUrl")),
        "image_url": _as_text(product.get("ImagePath")),
        "availability": _as_text(product.get("Availability")),
        "stock_quantity": product.get("AvailabilityInStock"),
        "availability_on_order": product.get("AvailabilityOnOrder") or [],
        "lifecycle": _as_text(product.get("LifecycleStatus")),
        "is_discontinued": _as_text(product.get("IsDiscontinued")),
        "suggested_replacement": _as_text(product.get("SuggestedReplacement")),
        "rohs_status": _as_text(product.get("ROHSStatus")),
        "lead_time": _as_text(product.get("LeadTime")),
        "minimum_order_quantity": product.get("Min"),
        "order_multiple": product.get("Mult"),
        "price_breaks": _mouser_prices(product.get("PriceBreaks")),
        "attributes": attributes,
        "canonical_attributes": canonical_attributes,
        "unmapped_attributes": unmapped_attributes,
        "search_query": query,
        "raw_provider": product,
    }


def search_mouser_part_number(
    part_number: str,
    *,
    api_key: str,
    limit: int = 50,
    opener: Callable[..., Any] | None = None,
) -> list[dict[str, Any]]:
    """Exact Mouser/MPN lookup using the documented part-number endpoint."""
    if not api_key:
        raise SupplierSearchError("Falta MOUSER_API_KEY.")
    part_number = part_number.strip()
    if not part_number:
        raise ValueError("El MPN no puede estar vacío.")
    limit = max(1, min(int(limit), 50))
    url = "https://api.mouser.com/api/v1/search/partnumber"
    url += "?" + urllib.parse.urlencode({"apiKey": api_key})
    payload = {
        "SearchByPartRequest": {
            "mouserPartNumber": part_number,
            "partSearchOptions": "Exact",
        }
    }
    response = _request_json(url, method="POST", payload=payload, opener=opener)
    search_results = response.get("SearchResults") or {}
    errors = response.get("Errors") or search_results.get("Errors") or []
    if errors:
        messages = "; ".join(
            _as_text(item.get("Message")) or str(item)
            for item in errors if isinstance(item, dict)
        )
        raise SupplierSearchError(messages or "Mouser reportó un error de búsqueda por MPN.")

    products = search_results.get("Parts") or []
    normalized = [
        normalize_mouser_product(item, f"MPN EXACTO: {part_number}")
        for item in products if isinstance(item, dict)
    ]
    return [
        item for item in normalized
        if (item.get("mpn") or "").strip().casefold() == part_number.casefold()
        or (item.get("distributor_part_number") or "").strip().casefold() == part_number.casefold()
    ][:limit]


def search_mouser(
    query: str,
    *,
    api_key: str,
    manufacturer: str | None = None,
    limit: int = 50,
    opener: Callable[..., Any] | None = None,
) -> list[dict[str, Any]]:
    if not api_key:
        raise SupplierSearchError("Falta MOUSER_API_KEY.")
    query = query.strip()
    if not query:
        raise ValueError("La consulta de Mouser no puede estar vacía.")
    limit = max(1, min(int(limit), 50))

    if manufacturer:
        url = "https://api.mouser.com/api/v2/search/keywordandmanufacturer"
        model = "SearchByKeywordMfrNameRequest"
        request_data = {
            "keyword": query,
            "manufacturerName": manufacturer,
            "records": limit,
            "startingRecord": 0,
        }
    else:
        url = "https://api.mouser.com/api/v2/search/keyword"
        model = "SearchByKeywordRequest"
        request_data = {
            "keyword": query,
            "records": limit,
            "startingRecord": 0,
        }

    url += "?" + urllib.parse.urlencode({"apiKey": api_key})
    payload = {model: request_data}
    response = _request_json(url, method="POST", payload=payload, opener=opener)
    search_results = response.get("SearchResults") or {}
    errors = response.get("Errors") or search_results.get("Errors") or []
    if errors:
        messages = "; ".join(
            _as_text(item.get("Message")) or str(item)
            for item in errors if isinstance(item, dict)
        )
        raise SupplierSearchError(messages or "Mouser reportó un error de búsqueda.")

    products = search_results.get("Parts") or []
    return [
        normalize_mouser_product(item, query)
        for item in products if isinstance(item, dict)
    ]


def _nexar_access_token(
    client_id: str,
    client_secret: str,
    *,
    opener: Callable[..., Any] | None = None,
) -> str:
    body = urllib.parse.urlencode({
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "scope": "supply.domain",
    }).encode("utf-8")
    request = urllib.request.Request(
        "https://identity.nexar.com/connect/token",
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    open_request = opener or urllib.request.urlopen
    try:
        with open_request(request, timeout=20.0) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise SupplierSearchError(f"No se pudo autenticar en Nexar/Octopart: {exc}") from exc
    token = payload.get("access_token") if isinstance(payload, dict) else None
    if not token:
        raise SupplierSearchError("Nexar no devolvió un access_token.")
    return str(token)


def _nexar_graphql_query(
    query: str,
    limit: int,
    country: str,
    currency: str,
    *,
    exact_mpn: bool = False,
    detail_level: str = "rich",
) -> str:
    q = json.dumps(query, ensure_ascii=False)
    country_value = json.dumps(country)
    currency_value = json.dumps(currency)
    search_field = "supSearchMpn" if exact_mpn else "supSearch"
    optional_fields = ""
    if detail_level == "rich":
        optional_fields = (
            "bestImage { url } bestDatasheet { url } "
            "specs { attribute { shortname name group } displayValue } category { name path } octopartUrl "
        )
    elif detail_level == "datasheet":
        optional_fields = "bestDatasheet { url } octopartUrl "
    return (
        "query SupplierSearch { "
        f"{search_field}(q: {q}, limit: {int(limit)}, country: {country_value}, currency: {currency_value}) {{ "
        f"hits results {{ part {{ mpn shortDescription manufacturer {{ name }} {optional_fields}"
        "estimatedFactoryLeadDays sellers(authorizedOnly: true) { company { name } country offers { sku moq packaging updated clickUrl inventoryLevel "
        "factoryLeadDays prices { price currency quantity } } } } } } }"
    )


def _nexar_optional_fields_unavailable(errors: list[Any]) -> bool:
    message = " ".join(
        _as_text(item.get("message")) or str(item)
        for item in errors if isinstance(item, dict)
    ).casefold()
    return any(marker in message for marker in (
        "cannot query field", "unknown field", "field is not available",
        "not included in your plan", "not authorized to access field",
    ))



def normalize_nexar_part(part: dict[str, Any], query: str) -> list[dict[str, Any]]:
    manufacturer = ((part.get("manufacturer") or {}).get("name"))
    mpn = _as_text(part.get("mpn"))
    description = _as_text(part.get("shortDescription"))
    sellers = part.get("sellers") or []
    best_image = part.get("bestImage") or {}
    best_datasheet = part.get("bestDatasheet") or {}
    category = part.get("category") or {}
    raw_attributes: dict[str, Any] = {}
    for spec in part.get("specs") or []:
        if not isinstance(spec, dict):
            continue
        attribute = spec.get("attribute") or {}
        label = _as_text(attribute.get("shortname")) or _as_text(attribute.get("name"))
        value = _as_text(spec.get("displayValue"))
        if label and value:
            raw_attributes[label] = value
    canonical, unmapped = map_supplier_attributes_to_canonical(raw_attributes)
    normalized: list[dict[str, Any]] = []
    for seller in sellers:
        company = (seller.get("company") or {}).get("name")
        for offer in seller.get("offers") or []:
            normalized.append({
                "provider": "Nexar / Octopart",
                "retrieved_at_utc": _retrieved_at_utc(),
                "manufacturer": _as_text(manufacturer),
                "mpn": mpn,
                "distributor_part_number": _as_text(offer.get("sku")),
                "description": description,
                "category": _as_text(category.get("name")),
                "datasheet_url": _as_text(best_datasheet.get("url")),
                "product_url": _as_text(offer.get("clickUrl") or part.get("octopartUrl")),
                "image_url": _as_text(best_image.get("url")),
                "availability": None,
                "stock_quantity": offer.get("inventoryLevel"),
                "lifecycle": None,
                "lead_time_days": offer.get("factoryLeadDays") or part.get("estimatedFactoryLeadDays"),
                "minimum_order_quantity": offer.get("moq"),
                "order_multiple": None,
                "packaging": _as_text(offer.get("packaging")),
                "seller": _as_text(company),
                "seller_country": _as_text(seller.get("country")),
                "offer_updated": _as_text(offer.get("updated")),
                "price_breaks": [
                    {"quantity": price.get("quantity"), "price": price.get("price"), "currency": price.get("currency")}
                    for price in (offer.get("prices") or [])
                ],
                "attributes": raw_attributes,
                "canonical_attributes": canonical,
                "unmapped_attributes": unmapped,
                "search_query": query,
                "raw_provider": {"part": part, "seller": seller, "offer": offer},
            })
    if not normalized:
        normalized.append({
            "provider": "Nexar / Octopart",
            "retrieved_at_utc": _retrieved_at_utc(),
            "manufacturer": _as_text(manufacturer),
            "mpn": mpn,
            "distributor_part_number": None,
            "description": description,
            "category": _as_text(category.get("name")),
            "datasheet_url": _as_text(best_datasheet.get("url")),
            "product_url": _as_text(part.get("octopartUrl")),
            "image_url": _as_text(best_image.get("url")),
            "availability": None,
            "stock_quantity": None,
            "lifecycle": None,
            "lead_time_days": part.get("estimatedFactoryLeadDays"),
            "minimum_order_quantity": None,
            "order_multiple": None,
            "packaging": None,
            "seller": None,
            "seller_country": None,
            "offer_updated": None,
            "price_breaks": [],
            "attributes": raw_attributes,
            "canonical_attributes": canonical,
            "unmapped_attributes": unmapped,
            "search_query": query,
            "raw_provider": {"part": part},
        })
    return normalized



def search_nexar(
    query: str,
    *,
    client_id: str,
    client_secret: str,
    country: str = "PE",
    currency: str = "USD",
    limit: int = 20,
    exact_mpn: bool = False,
    opener: Callable[..., Any] | None = None,
) -> list[dict[str, Any]]:
    if not client_id or not client_secret:
        raise SupplierSearchError("Faltan NEXAR_CLIENT_ID y/o NEXAR_CLIENT_SECRET.")
    if not query.strip():
        raise ValueError("La consulta de Nexar no puede estar vacía.")
    limit = max(1, min(int(limit), 50))
    token = _nexar_access_token(client_id, client_secret, opener=opener)
    response: dict[str, Any] = {}
    for detail_level in ("rich", "datasheet", "basic"):
        payload = {
            "query": _nexar_graphql_query(
                query, limit, country, currency,
                exact_mpn=exact_mpn, detail_level=detail_level
            )
        }
        response = _request_json(
            "https://api.nexar.com/graphql",
            method="POST",
            headers={"Authorization": f"Bearer {token}"},
            payload=payload,
            opener=opener,
        )
        errors = response.get("errors") or []
        if not errors:
            break
        if detail_level == "basic" or not _nexar_optional_fields_unavailable(errors):
            messages = "; ".join(
                _as_text(item.get("message")) or str(item)
                for item in errors if isinstance(item, dict)
            )
            raise SupplierSearchError(messages or "Nexar devolvió errores GraphQL.")
    if response.get("errors"):
        messages = "; ".join(
            _as_text(item.get("message")) or str(item)
            for item in response["errors"] if isinstance(item, dict)
        )
        raise SupplierSearchError(messages or "Nexar devolvió errores GraphQL.")

    data = response.get("data") or {}
    search_field = "supSearchMpn" if exact_mpn else "supSearch"
    search = data.get(search_field) or {}
    results = []
    for item in search.get("results") or []:
        part = item.get("part") or {}
        if isinstance(part, dict):
            results.extend(normalize_nexar_part(part, query))
    if exact_mpn:
        requested_mpn = query.strip().casefold()
        results = [
            item for item in results
            if (item.get("mpn") or "").strip().casefold() == requested_mpn
        ]
    return results


def provider_status(credentials: SupplierCredentials | None = None) -> list[dict[str, Any]]:
    credentials = credentials or SupplierCredentials.from_environment()
    return [
        {
            "provider": "Mouser",
            "configured": bool(credentials.mouser_api_key),
            "scope": "Componentes electrónicos, automatización, protecciones y accesorios disponibles en su catálogo.",
            "credential": "MOUSER_API_KEY",
        },
        {
            "provider": "Nexar / Octopart",
            "configured": bool(credentials.nexar_client_id and credentials.nexar_client_secret),
            "scope": "Agregador de componentes electrónicos, MPN, distribuidores, precios e inventario.",
            "credential": "NEXAR_CLIENT_ID / NEXAR_CLIENT_SECRET",
        },
        {
            "provider": "DigiKey",
            "configured": bool(credentials.digikey_client_id and credentials.digikey_client_secret),
            "scope": "Catálogo electrónico con búsqueda por MPN, atributos, stock, precios, datasheet e imágenes; disponibilidad regional solo en sitios soportados.",
            "credential": "DIGIKEY_CLIENT_ID / DIGIKEY_CLIENT_SECRET",
        },
        {
            "provider": "Catálogo OEM / distribuidor",
            "configured": True,
            "scope": "Registro manual trazable para módulos FV, MPPT, inversores, baterías, medidores y equipos no indexados en agregadores electrónicos.",
            "credential": "Documentación y URL de fuente",
        },
    ]


def build_parametric_search_query(
    component_family: str,
    requirements: dict[str, Any] | None = None,
    user_query: str | None = None,
) -> str:
    """Build a readable provider query; constraints are evaluated separately."""
    tokens = [component_family.strip()] if component_family.strip() else []
    if user_query and user_query.strip():
        tokens.insert(0, user_query.strip())

    definitions = {item["id"]: item for item in get_attributes()}
    operator_terms = {
        ">=": "minimum",
        "<=": "maximum",
        ">": "above",
        "<": "below",
        "==": "exact",
    }
    for name, raw in (requirements or {}).items():
        rule = raw if isinstance(raw, dict) else {"value": raw}
        value = rule.get("value")
        if value is None or isinstance(value, bool):
            continue
        definition = definitions.get(name, {})
        aliases = definition.get("aliases") or []
        label = aliases[0] if aliases else definition.get("label") or name.replace("_", " ")
        unit = rule.get("unit") or definition.get("unit")
        operator = operator_terms.get(rule.get("operator"), "")
        if isinstance(value, (int, float)):
            formatted = f"{value:g}"
        else:
            formatted = str(value).strip()
        if formatted:
            tokens.append(" ".join(
                part for part in (operator, label, formatted, unit if unit and unit != "—" else "")
                if part
            ))
    return " ".join(tokens).strip()


def evaluate_candidate_constraints(
    candidate: dict[str, Any],
    constraints: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Evaluate only exact numeric attributes that the provider actually returned."""
    attributes = candidate.get("canonical_attributes") or candidate.get("attributes") or {}
    checks: list[dict[str, Any]] = []
    for name, rule in constraints.items():
        actual_record = attributes.get(name)
        actual = (
            actual_record.get("value")
            if isinstance(actual_record, dict)
            else actual_record
        )
        required = rule.get("value")
        operator = rule.get("operator", ">=")
        expected_unit = str(rule.get("unit") or "").strip().casefold()
        actual_unit = (
            str(actual_record.get("unit") or "").strip().casefold()
            if isinstance(actual_record, dict)
            else ""
        )
        if actual is None or required is None:
            checks.append({
                "attribute": name,
                "status": "HOLD",
                "actual": actual,
                "required": required,
                "reason": "El proveedor no devolvió el atributo normalizado; revisar ficha OEM.",
            })
            continue
        if not expected_unit or actual_unit != expected_unit:
            checks.append({
                "attribute": name,
                "status": "HOLD",
                "actual": actual,
                "actual_unit": actual_unit or None,
                "required": required,
                "required_unit": expected_unit,
                "reason": "La unidad canónica requerida no está definida o no coincide con la del proveedor; no se compara sin conversión.",
            })
            continue
        try:
            actual_value = float(actual)
            required_value = float(required)
        except (TypeError, ValueError):
            if operator == "==":
                passed = str(actual).strip().casefold() == str(required).strip().casefold()
                checks.append({
                    "attribute": name,
                    "status": "CANDIDATE_PASS" if passed else "CANDIDATE_FAIL",
                    "actual": actual,
                    "required": required,
                    "operator": operator,
                    "reason": "Comparación categórica exacta; requiere verificación OEM.",
                })
            else:
                checks.append({
                    "attribute": name,
                    "status": "HOLD",
                    "actual": actual,
                    "required": required,
                    "reason": "Atributo no numérico; solo se admite comparación categórica exacta (==).",
                })
            continue
        passed = {
            ">=": actual_value >= required_value,
            "<=": actual_value <= required_value,
            ">": actual_value > required_value,
            "<": actual_value < required_value,
            "==": actual_value == required_value,
        }.get(operator)
        status = "HOLD" if passed is None else ("CANDIDATE_PASS" if passed else "CANDIDATE_FAIL")
        checks.append({
            "attribute": name,
            "status": status,
            "actual": actual_value,
            "required": required_value,
            "operator": operator,
            "reason": "Comparación preliminar de catálogo; no sustituye evidencia OEM.",
        })
    statuses = {item["status"] for item in checks}
    if not checks:
        return {
            "status": "HOLD",
            "checks": [],
            "reason": "No hay restricciones paramétricas; no se puede evaluar compatibilidad del candidato.",
        }
    overall = (
        "CANDIDATE_FAIL" if "CANDIDATE_FAIL" in statuses
        else "HOLD" if "HOLD" in statuses
        else "CANDIDATE_PASS"
    )
    return {"status": overall, "checks": checks}


_DIGIKEY_SITE_CODES = {
    "AT", "AU", "BE", "BG", "BR", "CA", "CH", "CN", "CZ", "DE", "DK", "EE",
    "ES", "FI", "FR", "GR", "HK", "HU", "IE", "IL", "IN", "IT", "JP", "KR",
    "LT", "LU", "LV", "MY", "NL", "NO", "NZ", "PH", "PL", "PT", "RO", "SE",
    "SG", "SI", "SK", "TH", "TW", "UK", "US", "VN", "ZA",
}
_DIGIKEY_CURRENCIES = {
    "AUD", "CAD", "CHF", "CNY", "CZK", "DKK", "EUR", "GBP", "HKD", "HUF",
    "ILS", "INR", "JPY", "KRW", "MYR", "NOK", "NZD", "PHP", "PLN", "RON",
    "SEK", "SGD", "THB", "TWD", "USD", "ZAR",
}
_DIGIKEY_TOKEN_CACHE: dict[tuple[str, str], tuple[str, float]] = {}


def _digikey_access_token(
    client_id: str,
    client_secret: str,
    *,
    opener: Callable[..., Any] | None = None,
) -> str:
    key = (client_id, client_secret)
    cached = _DIGIKEY_TOKEN_CACHE.get(key)
    if cached and cached[1] > monotonic() + 45:
        return cached[0]

    payload = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "grant_type": "client_credentials",
    }).encode("utf-8")
    request = urllib.request.Request(
        "https://api.digikey.com/v1/oauth2/token",
        data=payload,
        headers={"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with (opener or urllib.request.urlopen)(request, timeout=20) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read(1200).decode("utf-8", errors="replace")
        raise SupplierSearchError(f"DigiKey OAuth respondió HTTP {exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SupplierSearchError(f"No se pudo obtener token OAuth de DigiKey: {exc}") from exc
    try:
        token_data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SupplierSearchError("DigiKey OAuth devolvió una respuesta no JSON válida.") from exc
    token = _as_text(token_data.get("access_token")) if isinstance(token_data, dict) else None
    if not token:
        raise SupplierSearchError("DigiKey OAuth no devolvió access_token.")
    try:
        expires_in = max(60, int(token_data.get("expires_in", 600)))
    except (TypeError, ValueError):
        expires_in = 600
    if opener is None:
        _DIGIKEY_TOKEN_CACHE[key] = (token, monotonic() + expires_in)
    return token


def normalize_digikey_product(product: dict[str, Any], query: str, currency: str) -> list[dict[str, Any]]:
    description_block = product.get("Description") or {}
    description = _as_text(description_block.get("ProductDescription"))
    detailed_description = _as_text(description_block.get("DetailedDescription"))
    raw_parameters: dict[str, Any] = {}
    for parameter in product.get("Parameters") or []:
        if not isinstance(parameter, dict):
            continue
        label = _as_text(parameter.get("ParameterText")) or _as_text(parameter.get("ParameterId"))
        value = _as_text(parameter.get("ValueText"))
        if label and value:
            raw_parameters[label] = value
    canonical, unmapped = map_supplier_attributes_to_canonical(raw_parameters)
    manufacturer = (product.get("Manufacturer") or {}).get("Name")
    mpn = _as_text(product.get("ManufacturerProductNumber"))
    status = (product.get("ProductStatus") or {}).get("Status")
    classifications = product.get("Classifications") or {}
    variations = product.get("ProductVariations") or []
    if not variations:
        variations = [{}]
    normalized: list[dict[str, Any]] = []
    for variation in variations:
        supplier = (variation.get("Supplier") or {}).get("Name")
        package = (variation.get("PackageType") or {}).get("Name")
        price_breaks = [
            {
                "quantity": price.get("BreakQuantity"),
                "price": price.get("UnitPrice"),
                "total_price": price.get("TotalPrice"),
                "currency": currency,
            }
            for price in (variation.get("StandardPricing") or [])
            if isinstance(price, dict)
        ]
        normalized.append({
            "provider": "DigiKey",
            "retrieved_at_utc": _retrieved_at_utc(),
            "manufacturer": _as_text(manufacturer),
            "mpn": mpn,
            "distributor_part_number": _as_text(variation.get("DigiKeyProductNumber")),
            "description": detailed_description or description,
            "category": _as_text((product.get("Category") or {}).get("Name")),
            "datasheet_url": _as_text(product.get("DatasheetUrl")),
            "product_url": _as_text(product.get("ProductUrl")),
            "image_url": _as_text(product.get("PhotoUrl")),
            "availability": _as_text(status),
            "stock_quantity": variation.get("QuantityAvailableforPackageType", product.get("QuantityAvailable")),
            "availability_on_order": product.get("ManufacturerPublicQuantity"),
            "lifecycle": _as_text(status),
            "is_discontinued": bool(product.get("Discontinued")),
            "is_end_of_life": bool(product.get("EndOfLife")),
            "ncnr": bool(product.get("Ncnr")),
            "normally_stocking": bool(product.get("NormallyStocking")),
            "backorder_not_allowed": bool(product.get("BackOrderNotAllowed")),
            "lead_time": _as_text(product.get("ManufacturerLeadWeeks")),
            "minimum_order_quantity": variation.get("MinimumOrderQuantity"),
            "order_multiple": variation.get("StandardPackage"),
            "price_breaks": price_breaks,
            "seller": _as_text(supplier),
            "package_type": _as_text(package),
            "rohs_status": _as_text(classifications.get("RohsStatus")),
            "reach_status": _as_text(classifications.get("ReachStatus")),
            "shipping_info": _as_text(product.get("ShippingInfo")),
            "attributes": raw_parameters,
            "canonical_attributes": canonical,
            "unmapped_attributes": unmapped,
            "search_query": query,
            "raw_provider": {"product": product, "variation": variation},
        })
    return normalized


def search_digikey(
    query: str,
    *,
    client_id: str,
    client_secret: str,
    destination_country: str = "US",
    currency: str = "USD",
    limit: int = 20,
    exact_mpn: bool = False,
    refresh_details: bool = True,
    opener: Callable[..., Any] | None = None,
) -> list[dict[str, Any]]:
    """Search DigiKey Product Information V4 for a supported regional site.

    DigiKey's site code is a catalogue/pricing locale, not proof of delivery.
    Unsupported countries (including Peru) are not silently mapped to another market.
    """
    site = str(destination_country or "").strip().upper()
    site = "UK" if site == "GB" else site
    if site not in _DIGIKEY_SITE_CODES:
        raise SupplierSearchError(
            f"DigiKey no dispone de un sitio regional para {destination_country!r}; "
            "no se consulta otro país como sustituto. Usa otro proveedor o una cotización OEM."
        )
    if not str(query or "").strip():
        raise SupplierSearchError("La búsqueda DigiKey requiere una consulta o MPN.")
    token = _digikey_access_token(client_id, client_secret, opener=opener)
    headers = {
        "Authorization": f"Bearer {token}",
        "X-DIGIKEY-Client-Id": client_id,
        "X-DIGIKEY-Locale-Site": site,
        "X-DIGIKEY-Locale-Language": "en",
    }
    requested_currency = str(currency or "").strip().upper()
    if requested_currency in _DIGIKEY_CURRENCIES:
        headers["X-DIGIKEY-Locale-Currency"] = requested_currency
    payload = {
        "Keywords": str(query).strip(),
        "Limit": max(1, min(int(limit), 50)),
        "Offset": 0,
    }
    response = _request_json(
        "https://api.digikey.com/products/v4/search/keyword",
        method="POST",
        headers=headers,
        payload=payload,
        timeout=25,
        opener=opener,
    )
    products = list(response.get("ExactMatches") or []) + list(response.get("Products") or [])
    seen: set[tuple[str, str]] = set()
    normalized: list[dict[str, Any]] = []
    actual_currency = (
        (response.get("SearchLocaleUsed") or {}).get("Currency")
        or requested_currency
        or "USD"
    )
    for product in products:
        if not isinstance(product, dict):
            continue
        mpn = _as_text(product.get("ManufacturerProductNumber"))
        if exact_mpn and (not mpn or mpn.casefold() != query.strip().casefold()):
            continue
        identity = (
            str((product.get("Manufacturer") or {}).get("Name") or "").casefold(),
            str(mpn or "").casefold(),
        )
        if identity in seen:
            continue
        seen.add(identity)
        for item in normalize_digikey_product(product, query, actual_currency):
            item["market_context_country"] = site
            item["market_context_currency"] = actual_currency
            item["delivery_country"] = destination_country
            item["delivery_status"] = "REGIONAL_INVENTORY_CONTEXT_ONLY"
            item["delivery_confirmed"] = False
            item["commercial_data_freshness"] = "LIVE_API_RESPONSE"
            normalized.append(item)
    return normalized[: max(1, min(int(limit), 50))]


