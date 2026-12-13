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
    map_supplier_attributes_to_canonical,
    provider_status,
    search_mouser,
    search_mouser_part_number,
    search_nexar,
    _nexar_graphql_query,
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
            "rated_current_a": {"value": 0.25},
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
            "Availability": "42 In Stock",
            "AvailabilityInStock": "42",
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
    assert product["stock_quantity"] == "42"
    assert product["retrieved_at_utc"]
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
        {
            "canonical_attributes": {
                "max_voltage_v": {
                    "value": 60,
                    "unit": "V",
                    "verification_status": "SUPPLIER_CATALOG_CANDIDATE",
                }
            }
        },
        {"max_voltage_v": {"operator": ">=", "value": 36, "unit": "V"}},
    )
    assert result["status"] == "CANDIDATE_PASS"
    assert result["checks"][0]["status"] == "CANDIDATE_PASS"


def test_candidate_constraint_holds_when_required_unit_is_not_declared():
    result = evaluate_candidate_constraints(
        {"attributes": {"max_voltage_v": "60"}},
        {"max_voltage_v": {"operator": ">=", "value": 36}},
    )
    assert result["status"] == "HOLD"
    assert result["checks"][0]["status"] == "HOLD"


def test_provider_status_reports_missing_credentials_without_secrets():
    status = provider_status(SupplierCredentials())
    assert len(status) == 3
    assert status[0]["configured"] is False
    assert status[1]["configured"] is False
    assert "MOUSER_API_KEY" in status[0]["credential"]



def test_mouser_attributes_map_only_by_exact_catalog_alias_and_convert_units():
    product = normalize_mouser_product(
        {
            "Manufacturer": "Example",
            "ManufacturerPartNumber": "DC-60V",
            "ProductAttributes": [
                {"AttributeName": "Rated Voltage (V)", "AttributeValue": "60 V"},
                {"AttributeName": "Maximum Input Voltage (V)", "AttributeValue": "60 V"},
            ],
        },
        "dc converter",
    )
    canonical = product["canonical_attributes"]
    assert canonical["rated_voltage_v"]["value"] == pytest.approx(60.0)
    assert canonical["rated_voltage_v"]["unit"] == "V"
    assert canonical["dc_input_voltage_max_v"]["value"] == pytest.approx(60.0)
    assert canonical["dc_input_voltage_max_v"]["verification_status"] == "SUPPLIER_CATALOG_CANDIDATE"


def test_supplier_numeric_attribute_without_explicit_unit_stays_hold():
    canonical, unmapped = map_supplier_attributes_to_canonical({
        "Rated Voltage": "60",
    })
    assert canonical["rated_voltage_v"]["value"] is None
    assert canonical["rated_voltage_v"]["verification_status"] == "HOLD"
    assert unmapped


def test_duplicate_supplier_attributes_do_not_choose_one_silently():
    canonical, unmapped = map_supplier_attributes_to_canonical({
        "Rated Voltage (V)": "60 V",
        "Tensión nominal (V)": "48 V",
    })
    assert "rated_voltage_v" not in canonical
    assert any("duplicado" in item["reason"] for item in unmapped)


def test_candidate_constraint_requires_canonical_unit_match():
    result = evaluate_candidate_constraints(
        {
            "canonical_attributes": {
                "rated_voltage_v": {
                    "value": 60.0,
                    "unit": "V",
                    "verification_status": "SUPPLIER_CATALOG_CANDIDATE",
                }
            }
        },
        {"rated_voltage_v": {"operator": ">=", "value": 48, "unit": "V"}},
    )
    assert result["status"] == "CANDIDATE_PASS"


def test_candidate_constraint_holds_on_unit_mismatch():
    result = evaluate_candidate_constraints(
        {
            "canonical_attributes": {
                "rated_voltage_v": {
                    "value": 60.0,
                    "unit": "V",
                    "verification_status": "SUPPLIER_CATALOG_CANDIDATE",
                }
            }
        },
        {"rated_voltage_v": {"operator": ">=", "value": 48, "unit": "kV"}},
    )
    assert result["status"] == "HOLD"


def test_candidate_with_no_constraints_is_not_reported_as_compatible():
    result = evaluate_candidate_constraints({"canonical_attributes": {}}, {})
    assert result["status"] == "HOLD"



def test_nexar_graphql_search_requests_authorized_sellers_and_supply_fields():
    query = _nexar_graphql_query(
        'isolated RS-485 "3.3 V"',
        limit=12,
        country="PE",
        currency="USD",
    )
    assert 'supSearch(q: "isolated RS-485 \\"3.3 V\\"", limit: 12' in query
    assert 'country: "PE"' in query
    assert 'currency: "USD"' in query
    assert "sellers(authorizedOnly: true)" in query
    assert "factoryLeadDays" in query
    assert "estimatedFactoryLeadDays" in query


def test_nexar_without_seller_offers_keeps_part_level_lead_time():
    rows = normalize_nexar_part(
        {
            "mpn": "TEST-MPN",
            "shortDescription": "Test component",
            "manufacturer": {"name": "Example"},
            "estimatedFactoryLeadDays": 21,
            "sellers": [],
        },
        "test component",
    )
    assert len(rows) == 1
    assert rows[0]["lead_time_days"] == 21
    assert rows[0]["retrieved_at_utc"]



def test_mouser_exact_mpn_search_uses_part_number_endpoint_and_filters_exact_result():
    captured = []
    payload = {
        "SearchResults": {
            "Parts": [
                {
                    "Manufacturer": "Texas Instruments",
                    "ManufacturerPartNumber": "ISO1410DWR",
                    "MouserPartNumber": "595-ISO1410DWR",
                    "Description": "Isolated RS-485 transceiver",
                },
                {
                    "Manufacturer": "Texas Instruments",
                    "ManufacturerPartNumber": "ISO1410DWRQ1",
                    "MouserPartNumber": "595-ISO1410DWRQ1",
                    "Description": "Automotive isolated RS-485 transceiver",
                },
            ],
        }
    }
    results = search_mouser_part_number(
        "ISO1410DWR",
        api_key="test-key",
        opener=_opener_for(payload, captured),
    )
    request, _ = captured[0]
    body = json.loads(request.data.decode("utf-8"))
    assert request.method == "POST"
    assert "/api/v1/search/partnumber?" in request.full_url
    assert body["SearchByPartRequest"]["mouserPartNumber"] == "ISO1410DWR"
    assert body["SearchByPartRequest"]["partSearchOptions"] == "Exact"
    assert len(results) == 1
    assert results[0]["mpn"] == "ISO1410DWR"


def test_nexar_exact_mpn_query_uses_mpn_matching_operation():
    query = _nexar_graphql_query(
        "ISO1410DWR",
        limit=5,
        country="PE",
        currency="USD",
        exact_mpn=True,
    )
    assert 'supSearchMpn(q: "ISO1410DWR"' in query
    assert "supSearch(" not in query



def test_nexar_exact_mpn_search_discards_near_matches():
    responses = [
        _Response({"access_token": "test-access-token"}),
        _Response({
            "data": {
                "supSearchMpn": {
                    "hits": 2,
                    "results": [
                        {"part": {"mpn": "ISO1410DWR", "manufacturer": {"name": "Texas Instruments"}}},
                        {"part": {"mpn": "ISO1410DWRQ1", "manufacturer": {"name": "Texas Instruments"}}},
                    ],
                }
            }
        }),
    ]

    def opener(_request, timeout=20):
        return responses.pop(0)

    results = search_nexar(
        "ISO1410DWR",
        client_id="test-client-id",
        client_secret="test-client-secret",
        exact_mpn=True,
        opener=opener,
    )
    assert len(results) == 1
    assert results[0]["mpn"] == "ISO1410DWR"
