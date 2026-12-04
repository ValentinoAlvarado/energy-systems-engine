from energy_engine.compatibility.universal import evaluate_connection


def verified():
    return {
        "verification_status": "VERIFIED_FROM_SOURCE",
        "source_reference": "datasheet.pdf",
        "source_location": "p. 3",
        "evidence_text": "OEM port ratings",
    }


def test_design_power_over_port_rating_fails():
    source_component = {"component_id": "source"}
    target_component = {"component_id": "load"}
    source_port = {
        "name": "out", "medium": "dc_power", "signal_type": "DC power",
        "direction": "output", "polarity": "+",
        "voltage_min_v": 10, "voltage_max_v": 15, "current_max_a": 20,
        "power_max_w": 200, "terminal_specification": "M6 stud", **verified(),
    }
    target_port = {
        "name": "in", "medium": "dc_power", "signal_type": "DC power",
        "direction": "input", "polarity": "+",
        "voltage_min_v": 10, "voltage_max_v": 15, "current_max_a": 20,
        "power_max_w": 100, "terminal_specification": "M6 stud", **verified(),
    }
    report = evaluate_connection(
        source_component, source_port, target_component, target_port,
        {"voltage_v": 12, "current_a": 5, "power_w": 150},
    )
    assert report.status == "FAIL"
    assert any(check.rule_id == "ELEC-POWER" and check.status == "FAIL" for check in report.checks)


def test_unmapped_signal_alias_is_hold_not_false_failure():
    source_component = {"component_id": "source"}
    target_component = {"component_id": "target"}
    source_port = {
        "name": "out", "medium": "dc_power", "signal_type": "DC bus",
        "direction": "output", "polarity": "+",
        "voltage_min_v": 10, "voltage_max_v": 15, "current_max_a": 20,
    }
    target_port = {
        "name": "in", "medium": "dc_power", "signal_type": "DC input",
        "direction": "input", "polarity": "+",
        "voltage_min_v": 10, "voltage_max_v": 15, "current_max_a": 20,
    }
    report = evaluate_connection(source_component, source_port, target_component, target_port)
    assert report.status == "HOLD"
    assert any(check.rule_id == "PORT-SIGNAL" and check.status == "HOLD" for check in report.checks)
