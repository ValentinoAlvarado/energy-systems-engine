import json
from pathlib import Path

from energy_engine.selection.material_sequence import ELECTRICAL_MATERIAL_STAGES


def test_ng_demo_165_has_seven_deterministic_material_stages():
    root = Path(__file__).resolve().parents[2]
    path = root / "data" / "reference_cases" / "ng-demo-165" / "device_selection_baseline.json"
    baseline = json.loads(path.read_text(encoding="utf-8"))
    stages = baseline["electrical_material_sequence"]

    assert [item["sequence"] for item in stages] == list(range(1, 8))
    assert {item["stage"] for item in stages} >= {
        "PV_GENERATION",
        "PV_DC_PROTECTION_AND_MPPT",
        "BESS_DC",
        "AC_DISTRIBUTION",
        "MEASUREMENT_AND_CONTROL",
        "PROTECTIVE_EARTH",
        "TERMINATIONS_AND_ENCLOSURE",
    }
    assert baseline["design_scope"]["priority"] == "DETERMINISTIC_ELECTRICAL_SYSTEM"
    assert "probabilistic_optimization_model" in baseline["design_scope"]["deferred_work"]


def test_reference_case_keeps_conditional_protection_out_of_mandatory_bom():
    root = Path(__file__).resolve().parents[2]
    path = root / "data" / "reference_cases" / "ng-demo-165" / "device_selection_baseline.json"
    baseline = json.loads(path.read_text(encoding="utf-8"))
    stages = {item["stage"]: item for item in baseline["electrical_material_sequence"]}
    assert "pv_string_fuse" in stages["PV_DC_PROTECTION_AND_MPPT"]["materials"]
    assert "SPD" in " ".join(stages["PV_DC_PROTECTION_AND_MPPT"]["gates"])
    assert next(
        item["requirement"]
        for stage in ELECTRICAL_MATERIAL_STAGES
        for item in stage["materials"]
        if item["slot_id"] == "pv_string_fuse"
    ) == "CONDITIONAL"
