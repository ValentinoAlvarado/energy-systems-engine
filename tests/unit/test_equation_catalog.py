import json
from pathlib import Path


def test_equation_catalog_has_unique_ids_and_required_traceability_fields():
    catalog_path = (
        Path(__file__).resolve().parents[2]
        / "data"
        / "catalogs"
        / "equation_catalog.json"
    )
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))

    assert len(catalog["domains"]) == 6
    equations = [
        equation
        for domain in catalog["domains"]
        for equation in domain["equations"]
    ]
    identifiers = [equation["id"] for equation in equations]

    assert len(equations) == 33
    assert len(identifiers) == len(set(identifiers))

    for domain in catalog["domains"]:
        assert domain["name"]
        assert domain["description"]
        for equation in domain["equations"]:
            assert equation["name"]
            assert equation["latex"]
            assert equation["status"] in {
                "implemented",
                "partial",
                "catalogued",
                "virtual",
            }
            assert "implementation" in equation
            assert "variables" in equation
            assert "parameters" in equation
            assert "measurements" in equation
            assert "assumptions" in equation
