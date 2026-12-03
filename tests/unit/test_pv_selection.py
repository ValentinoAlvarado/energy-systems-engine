import pytest

from energy_engine.selection.pv_selection import (
    evaluate_pv_requirements,
    pareto_front_capex_vs_power,
    product_record_from_candidates,
)


def _product(product_id, model, pmax, voc, price):
    candidates = [
        {
            "canonical_name": "pv.maximum_power",
            "value": pmax,
            "unit": "W",
            "verification_status": "UNVERIFIED_CANDIDATE",
            "provenance": {"page_number": 1},
        },
        {
            "canonical_name": "pv.open_circuit_voltage",
            "value": voc,
            "unit": "V",
            "verification_status": "UNVERIFIED_CANDIDATE",
            "provenance": {"page_number": 1},
        },
    ]
    product = product_record_from_candidates(
        product_id=product_id,
        source_file=f"{model}.pdf",
        source_sha256=None,
        model=model,
        candidates=candidates,
    )
    product["offer"] = {"price_pen": price}
    return product


def test_unknown_required_attribute_does_not_pass():
    product = _product("p1", "PV-165", 165, 22.35, 450)
    result = evaluate_pv_requirements(
        product,
        {"minimum_pmax_w": 150, "maximum_isc_a": 10},
    )

    assert result["status"] == "NOT_VERIFIED"
    assert [check["status"] for check in result["checks"]] == ["PASS", "UNKNOWN"]


def test_explicit_requirement_failure_is_not_feasible():
    product = _product("p1", "PV-165", 165, 22.35, 450)
    result = evaluate_pv_requirements(
        product,
        {"minimum_pmax_w": 180, "maximum_voc_v": 30},
    )

    assert result["status"] == "NOT_FEASIBLE"
    assert [check["status"] for check in result["checks"]] == ["FAIL", "PASS"]


def test_pareto_front_minimizes_pen_price_and_maximizes_power():
    products = [
        _product("cheap-low", "PV-100", 100, 22, 300),
        _product("balanced", "PV-165", 165, 22.35, 400),
        _product("expensive-high", "PV-200", 200, 37, 700),
        _product("dominated", "PV-150", 150, 23, 500),
    ]

    front = pareto_front_capex_vs_power(products)

    assert set(front) == {"cheap-low", "balanced", "expensive-high"}
    assert "dominated" not in front


def test_pareto_excludes_products_that_fail_technical_requirements():
    products = [
        _product("pass", "PV-165", 165, 22.35, 400),
        _product("fail", "PV-200", 200, 37.75, 350),
    ]

    front = pareto_front_capex_vs_power(
        products,
        {"maximum_voc_v": 30},
    )

    assert front == ["pass"]


def test_price_is_not_invented_when_offer_is_missing():
    product = _product("p1", "PV-165", 165, 22.35, None)
    assert pareto_front_capex_vs_power([product]) == []
