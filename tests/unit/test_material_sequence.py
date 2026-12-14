from energy_engine.catalog.registry import get_component_types, get_formulas
from energy_engine.selection.material_sequence import ELECTRICAL_MATERIAL_STAGES, build_material_sequence_matrix


def test_material_sequence_has_seven_ordered_electrical_stages_and_separate_pe_path():
    assert [stage["sequence"] for stage in ELECTRICAL_MATERIAL_STAGES] == list(range(1, 8))
    assert [stage["stage_id"] for stage in ELECTRICAL_MATERIAL_STAGES] == [
        "PV_GENERATION", "PV_DC_PROTECTION_AND_MPPT", "BESS_DC", "AC_DISTRIBUTION",
        "MEASUREMENT_AND_CONTROL", "PROTECTIVE_EARTH", "TERMINATIONS_AND_ENCLOSURE",
    ]
    pe = next(stage for stage in ELECTRICAL_MATERIAL_STAGES if stage["stage_id"] == "PROTECTIVE_EARTH")
    pe_slots = {item["slot_id"] for item in pe["materials"]}
    assert {"protective_earth_bar", "grounding_conductor", "protective_bonding_kit", "earth_electrode"}.issubset(pe_slots)


def test_material_stage_component_and_formula_references_resolve():
    component_ids = {item["id"] for item in get_component_types()}
    formula_ids = {item["id"] for item in get_formulas()}
    for stage in ELECTRICAL_MATERIAL_STAGES:
        for material in stage["materials"]:
            assert material["component_type_id"] in component_ids
            assert set(material.get("equation_ids", ())).issubset(formula_ids)


def test_material_matrix_does_not_promote_selected_mpn_to_engineering_pass():
    matrix = build_material_sequence_matrix(
        selected_components={"pv_module": {"manufacturer": "CSUN", "model": "CSUN165-36M", "oem_verification_status": "PENDING"}},
        formulas=get_formulas(),
    )
    pv = next(row for row in matrix["rows"] if row["Rol"] == "pv_module")
    assert pv["Estado de selección"] == "SELECTED_HOLD"
    assert matrix["selection_is_not_release"] is True
    assert "PASS" not in {row["Estado de selección"] for row in matrix["rows"]}


def test_material_sequence_covers_all_visible_optional_roles():
    slots = {item["slot_id"] for stage in ELECTRICAL_MATERIAL_STAGES for item in stage["materials"]}
    assert {"transformer", "industrial_iot_gateway", "earth_electrode"}.issubset(slots)


def test_conditional_materials_are_not_assumed_required():
    matrix = build_material_sequence_matrix(formulas=get_formulas())
    gpv = next(row for row in matrix["rows"] if row["Rol"] == "pv_string_fuse")
    assert gpv["Aplicabilidad"] == "CONDITIONAL"
    assert gpv["Estado de selección"] == "NOT_SELECTED"



def test_material_sequence_study_references_resolve():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    catalog = json.loads(
        (root / "data" / "catalogs" / "engineering_study_catalog.json").read_text(encoding="utf-8")
    )
    study_ids = {item["id"] for item in catalog["models"]}
    referenced = {
        study_id
        for stage in ELECTRICAL_MATERIAL_STAGES
        for material in stage["materials"]
        for study_id in material.get("study_ids", ())
    }
    assert referenced <= study_ids



def test_battery_fast_fuse_and_dc_breaker_are_separate_mandatory_functions():
    bess = next(stage for stage in ELECTRICAL_MATERIAL_STAGES if stage["stage_id"] == "BESS_DC")
    items = {item["slot_id"]: item for item in bess["materials"]}
    assert items["battery_main_fuse"]["requirement"] == "REQUIRED"
    assert "fusible rápido" in items["battery_main_fuse"]["applicability"].lower()
    assert items["battery_main_breaker"]["requirement"] == "REQUIRED"
    assert items["battery_main_breaker"]["component_type_id"] == "circuit_breaker"
    assert items["battery_disconnect"]["component_type_id"] == "disconnect_switch"
    assert len({items["battery_main_fuse"]["component_type_id"], items["battery_main_breaker"]["component_type_id"], items["battery_disconnect"]["component_type_id"]}) == 3
