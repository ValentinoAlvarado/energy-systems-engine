from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable


class SupplierSearchError(RuntimeError):
    """Supplier API failure with a safe, user-facing diagnostic."""


@dataclass(frozen=True)
class SupplierCredentials:
    mouser_api_key: str | None = None
    nexar_client_id: str | None = None
    nexar_client_secret: str | None = None

    @classmethod
    def from_environment(cls) -> "SupplierCredentials":
        return cls(
            mouser_api_key=os.getenv("MOUSER_API_KEY"),
            nexar_client_id=os.getenv("NEXAR_CLIENT_ID"),
            nexar_client_secret=os.getenv("NEXAR_CLIENT_SECRET"),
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


def _as_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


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

    return {
        "provider": "Mouser",
        "manufacturer": _as_text(product.get("Manufacturer")),
        "mpn": _as_text(product.get("ManufacturerPartNumber")),
        "distributor_part_number": _as_text(product.get("MouserPartNumber")),
        "description": _as_text(product.get("Description")),
        "category": _as_text(product.get("Category")),
        "datasheet_url": _as_text(product.get("DataSheetUrl")),
        "product_url": _as_text(product.get("ProductDetailUrl")),
        "image_url": _as_text(product.get("ImagePath")),
        "availability": _as_text(product.get("Availability")),
        "lifecycle": _as_text(product.get("LifecycleStatus")),
        "lead_time": _as_text(product.get("LeadTime")),
        "minimum_order_quantity": product.get("Min"),
        "order_multiple": product.get("Mult"),
        "price_breaks": _mouser_prices(product.get("PriceBreaks")),
        "attributes": attributes,
        "search_query": query,
        "raw_provider": product,
    }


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
    errors = search_results.get("Errors") or []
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


def _nexar_graphql_query(query: str, limit: int, country: str, currency: str) -> str:
    # JSON quoting safely escapes all user-entered search characters inside GraphQL strings.
    q = json.dumps(query, ensure_ascii=False)
    country_value = json.dumps(country)
    currency_value = json.dumps(currency)
    return (
        "query SupplierSearch { "
        f"supSearch(q: {q}, limit: {int(limit)}, country: {country_value}, currency: {currency_value}) {{ "
        "hits results { part { mpn shortDescription manufacturer { name } "
        "sellers(authorizedOnly: true) { company { name } offers { clickUrl inventoryLevel "
        "factoryLeadDays prices { price currency quantity } } } } } } }"
    )


def normalize_nexar_part(part: dict[str, Any], query: str) -> list[dict[str, Any]]:
    manufacturer = ((part.get("manufacturer") or {}).get("name"))
    mpn = _as_text(part.get("mpn"))
    description = _as_text(part.get("shortDescription"))
    sellers = part.get("sellers") or []
    normalized: list[dict[str, Any]] = []
    for seller in sellers:
        company = (seller.get("company") or {}).get("name")
        for offer in seller.get("offers") or []:
            normalized.append({
                "provider": "Nexar / Octopart",
                "manufacturer": _as_text(manufacturer),
                "mpn": mpn,
                "distributor_part_number": None,
                "description": description,
                "category": None,
                "datasheet_url": None,
                "product_url": _as_text(offer.get("clickUrl")),
                "image_url": None,
                "availability": None,
                "stock_quantity": offer.get("inventoryLevel"),
                "lifecycle": None,
                "lead_time_days": offer.get("factoryLeadDays"),
                "minimum_order_quantity": None,
                "order_multiple": None,
                "price_breaks": [
                    {
                        "quantity": price.get("quantity"),
                        "price": price.get("price"),
                        "currency": price.get("currency"),
                    }
                    for price in (offer.get("prices") or [])
                ],
                "seller": _as_text(company),
                "attributes": {},
                "search_query": query,
                "raw_provider": {"part": part, "offer": offer},
            })
    if not normalized:
        normalized.append({
            "provider": "Nexar / Octopart",
            "manufacturer": _as_text(manufacturer),
            "mpn": mpn,
            "distributor_part_number": None,
            "description": description,
            "category": None,
            "datasheet_url": None,
            "product_url": None,
            "image_url": None,
            "availability": None,
            "stock_quantity": None,
            "lifecycle": None,
            "lead_time_days": None,
            "minimum_order_quantity": None,
            "order_multiple": None,
            "price_breaks": [],
            "seller": None,
            "attributes": {},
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
    opener: Callable[..., Any] | None = None,
) -> list[dict[str, Any]]:
    if not client_id or not client_secret:
        raise SupplierSearchError("Faltan NEXAR_CLIENT_ID y/o NEXAR_CLIENT_SECRET.")
    if not query.strip():
        raise ValueError("La consulta de Nexar no puede estar vacía.")
    limit = max(1, min(int(limit), 50))
    token = _nexar_access_token(client_id, client_secret, opener=opener)
    payload = {
        "query": _nexar_graphql_query(query, limit, country, currency)
    }
    response = _request_json(
        "https://api.nexar.com/graphql",
        method="POST",
        headers={"Authorization": f"Bearer {token}"},
        payload=payload,
        opener=opener,
    )
    if response.get("errors"):
        messages = "; ".join(
            _as_text(item.get("message")) or str(item)
            for item in response["errors"] if isinstance(item, dict)
        )
        raise SupplierSearchError(messages or "Nexar devolvió errores GraphQL.")

    data = response.get("data") or {}
    search = data.get("supSearch") or {}
    results = []
    for item in search.get("results") or []:
        part = item.get("part") or {}
        if isinstance(part, dict):
            results.extend(normalize_nexar_part(part, query))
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
    """Build a traceable keyword query; do not present keyword matching as compliance."""
    tokens = [component_family.strip()] if component_family.strip() else []
    if user_query and user_query.strip():
        tokens.insert(0, user_query.strip())

    aliases = {
        "rated_voltage_v": "V",
        "maximum_voltage_v": "V",
        "rated_current_a": "A",
        "maximum_current_a": "A",
        "rated_power_w": "W",
        "continuous_power_w": "W",
        "surge_power_w": "W",
        "capacity_ah": "Ah",
        "nominal_voltage_v": "V",
        "cross_section_mm2": "mm2",
        "breaking_capacity_ka": "kA",
        "pv_dc_power_estimate_w": "W",
        "mppt_battery_charge_current_a": "A",
        "inverter_dc_current_continuous_a": "A",
        "inverter_dc_current_surge_a": "A",
        "battery_bank_nominal_energy_kwh": "kWh",
        "dc_voltage_drop_v": "V",
        "corrected_ampacity_a": "A",
        "pv_design_current_a": "A",
        "string_voc_cold_v": "V",
        "string_vmp_hot_v": "V",
        "array_isc_a": "A",
        "ac_active_power_w": "W",
    }
    for name, raw in (requirements or {}).items():
        value = raw.get("value") if isinstance(raw, dict) else raw
        unit = aliases.get(name)
        if value is None or isinstance(value, bool):
            continue
        if isinstance(value, (int, float)):
            formatted = f"{value:g}"
        else:
            formatted = str(value).strip()
        if formatted:
            tokens.append(f"{name.replace('_', ' ')} {formatted}{' ' + unit if unit else ''}")
    return " ".join(tokens).strip()


def evaluate_candidate_constraints(
    candidate: dict[str, Any],
    constraints: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Evaluate only exact numeric attributes that the provider actually returned."""
    attributes = candidate.get("attributes") or {}
    checks: list[dict[str, Any]] = []
    for name, rule in constraints.items():
        actual = attributes.get(name)
        required = rule.get("value")
        operator = rule.get("operator", ">=")
        if actual is None or required is None:
            checks.append({
                "attribute": name,
                "status": "HOLD",
                "actual": actual,
                "required": required,
                "reason": "El proveedor no devolvió el atributo normalizado; revisar ficha OEM.",
            })
            continue
        try:
            actual_value = float(actual)
            required_value = float(required)
        except (TypeError, ValueError):
            checks.append({
                "attribute": name,
                "status": "HOLD",
                "actual": actual,
                "required": required,
                "reason": "Atributo no numérico o unidad no normalizada.",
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
    overall = (
        "CANDIDATE_FAIL" if "CANDIDATE_FAIL" in statuses
        else "HOLD" if "HOLD" in statuses
        else "CANDIDATE_PASS"
    )
    return {"status": overall, "checks": checks}
