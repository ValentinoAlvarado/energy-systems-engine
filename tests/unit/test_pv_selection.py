import pytest

from energy_engine.selection.pv_selection import (
    evaluate_pv_requirements,
    pareto_front_capex_vs_power,
    product_record_from_candidates,
    build_pv_comparison_rows,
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



def test_system_voltage_requirement_uses_module_rating_not_voc():
    product = _product("p1", "PV-165", 165, 22.35, 450)
    product["attributes"]["pv.maximum_system_voltage"] = {
        "label": "Tensión máxima del sistema",
        "value": 1000.0,
        "unit": "V",
        "verification_status": "UNVERIFIED_CANDIDATE",
        "provenance": {"page_number": 1},
    }

    result = evaluate_pv_requirements(
        product,
        {"minimum_system_voltage_rating_v": 48},
    )

    assert result["status"] == "FEASIBLE"
    assert result["checks"][0]["actual"] == pytest.approx(1000.0)


def test_comparison_rows_include_full_specification_and_offer_metadata():
    product = _product("p1", "PV-165", 165, 22.35, 450)
    product["brand"] = "RED SOLAR"
    product["manufacturer"] = "CSUN"
    product["attributes"]["pv.dimensions"] = {
        "value": "1480x670x35",
        "unit": "mm",
    }
    product["offer"].update({
        "seller": "Distribuidor A",
        "price_date": "2026-12-03",
        "price_basis": "Cotización formal",
        "availability": "Por cotizar",
        "warranty_years": 10,
        "source_reference": "COT-001",
    })

    row = build_pv_comparison_rows([product])[0]

    assert row["Marca"] == "RED SOLAR"
    assert row["Fabricante"] == "CSUN"
    assert row["Dimensiones (mm)"] == "1480x670x35"
    assert row["Precio (PEN)"] == pytest.approx(450.0)
    assert row["Garantía (años)"] == pytest.approx(10.0)
    assert row["Referencia de oferta"] == "COT-001"
