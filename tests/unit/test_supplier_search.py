from __future__ import annotations

import json
from typing import Any

import pytest

from energy_engine.sourcing.supplier_search import (
    SupplierCredentials,
    build_parametric_search_query,
    evaluate_candidate_constraints,
    normalize_mouser_product,
    normalize_nexar_part,
    provider_status,
    search_mouser,
)


class _Response:
    def __init__(self, payload: dict[str, Any]):
        self._payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self):
        return self._payload


def _opener_for(payload: dict[str, Any], captured: list[Any] | None = None):
    def opener(request, timeout=20):
        if captured is not None:
            captured.append((request, timeout))
        return _Response(payload)
    return opener


def test_build_parametric_search_query_includes_only_supplied_constraints():
    query = build_parametric_search_query(
        "interfaz RS-485 aislada",
        {
            "rated_voltage_v": {"value": 5},
            "maximum_current_a": {"value": 0.25},
            "unknown_value": {"value": None},
        },
        "half duplex transceiver",
    )
    assert "interfaz RS-485 aislada" in query
    assert "half duplex transceiver" in query
    assert "5 V" in query
    assert "0.25 A" in query
    assert "unknown_value" not in query


def test_normalize_mouser_product_preserves_mpn_datasheet_and_price_breaks():
    product = normalize_mouser_product(
        {
            "Manufacturer": "Texas Instruments",
            "ManufacturerPartNumber": "ISO1410DWR",
            "MouserPartNumber": "595-ISO1410DWR",
            "Description": "Isolated RS-485 transceiver",
            "DataSheetUrl": "https://example.test/datasheet.pdf",
            "ProductDetailUrl": "https://example.test/product",
            "Availability": "In Stock",
            "LifecycleStatus": "Active",
            "PriceBreaks": [{"Quantity": 1, "Price": "4.20", "Currency": "USD"}],
            "ProductAttributes": [{"AttributeName": "Isolation", "AttributeValue": "2.5 kVrms"}],
        },
        "isolated rs485",
    )
    assert product["manufacturer"] == "Texas Instruments"
    assert product["mpn"] == "ISO1410DWR"
    assert product["datasheet_url"].endswith(".pdf")
    assert product["price_breaks"][0]["currency"] == "USD"
    assert product["attributes"]["Isolation"] == "2.5 kVrms"


def test_search_mouser_uses_v2_keyword_endpoint_and_normalizes_response():
    captured = []
    payload = {
        "SearchResults": {
            "Parts": [{
                "Manufacturer": "EPEVER",
                "ManufacturerPartNumber": "TEST-MPN",
                "MouserPartNumber": "TEST-DISTRIBUTOR-PN",
                "Description": "DC converter",
            }],
            "Errors": [],
        }
    }
    result = search_mouser(
        "dc dc converter",
        api_key="test-key",
        limit=12,
        opener=_opener_for(payload, captured),
    )
    request, _ = captured[0]
    assert request.method == "POST"
    assert "/api/v2/search/keyword?" in request.full_url
    body = json.loads(request.data.decode("utf-8"))
    assert body["SearchByKeywordRequest"]["records"] == 12
    assert result[0]["mpn"] == "TEST-MPN"


def test_mouser_search_rejects_empty_query():
    with pytest.raises(ValueError):
        search_mouser(" ", api_key="test-key")


def test_normalize_nexar_part_expands_authorized_seller_offers():
    rows = normalize_nexar_part(
        {
            "mpn": "ISO1410DWR",
            "shortDescription": "Isolated RS-485 transceiver",
            "manufacturer": {"name": "Texas Instruments"},
            "sellers": [{
                "company": {"name": "Mouser"},
                "offers": [{
                    "clickUrl": "https://example.test/offer",
                    "inventoryLevel": 250,
                    "factoryLeadDays": 14,
                    "prices": [{"price": 4.2, "currency": "USD", "quantity": 1}],
                }],
            }],
        },
        "isolated rs485",
    )
    assert len(rows) == 1
    assert rows[0]["provider"] == "Nexar / Octopart"
    assert rows[0]["seller"] == "Mouser"
    assert rows[0]["stock_quantity"] == 250
    assert rows[0]["price_breaks"][0]["price"] == 4.2


def test_candidate_constraints_never_pass_when_provider_did_not_return_attribute():
    result = evaluate_candidate_constraints(
        {"attributes": {}},
        {"max_voltage_v": {"operator": ">=", "value": 36}},
    )
    assert result["status"] == "HOLD"
    assert result["checks"][0]["status"] == "HOLD"


def test_candidate_constraints_are_preliminary_not_verified_pass():
    result = evaluate_candidate_constraints(
        {"attributes": {"max_voltage_v": "60"}},
        {"max_voltage_v": {"operator": ">=", "value": 36}},
    )
    assert result["status"] == "CANDIDATE_PASS"
    assert result["checks"][0]["status"] == "CANDIDATE_PASS"


def test_provider_status_reports_missing_credentials_without_secrets():
    status = provider_status(SupplierCredentials())
    assert len(status) == 3
    assert status[0]["configured"] is False
    assert status[1]["configured"] is False
    assert "MOUSER_API_KEY" in status[0]["credential"]
