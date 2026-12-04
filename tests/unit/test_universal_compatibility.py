from energy_engine.compatibility.universal import evaluate_connection


def component(component_id):
    return {"component_id": component_id}


def verified(source_reference="datasheet.pdf", source_location="p. 1"):
    return {
        "verification_status": "VERIFIED_FROM_SOURCE",
        "source_reference": source_reference,
        "source_location": source_location,
        "evidence_text": "OEM table row / port specification",
    }


def dc_port(name, direction, polarity, vmin=10.0, vmax=15.0, imax=10.0):
    return {
        "port_id": name,
        "name": name,
        "medium": "dc_power",
        "signal_type": "DC power",
        "direction": direction,
        "polarity": polarity,
        "voltage_min_v": vmin,
        "voltage_max_v": vmax,
        "current_max_a": imax,
        "terminal_specification": "M6 stud terminal",
        **verified(),
    }


def test_complete_dc_connection_passes_with_verified_port_evidence():
    source = dc_port("DC+", "output", "+")
    target = dc_port("DC input +", "input", "+")
    report = evaluate_connection(
        component("generic-source"),
        source,
        component("unlisted-brand-converter"),
        target,
        {"voltage_v": 12.0, "current_a": 5.0},
    )
    assert report.status == "PASS"
    assert all(check.status == "PASS" for check in report.checks)


def test_known_medium_mismatch_fails_without_brand_logic_when_evidence_is_verified():
    source = {
        "name": "water outlet", "medium": "fluid_flow",
        "signal_type": "water", "direction": "output", **verified(),
    }
    target = {
        "name": "AC input", "medium": "ac_power",
        "signal_type": "AC", "direction": "input", **verified(),
    }
    report = evaluate_connection(component("pump"), source, component("drive"), target)
    assert report.status == "FAIL"
    assert any(check.rule_id == "PORT-MEDIUM" and check.status == "FAIL" for check in report.checks)


def test_unverified_medium_mismatch_is_hold_not_definitive_fail():
    source = {
        "name": "water outlet", "medium": "fluid_flow",
        "signal_type": "water", "direction": "output",
    }
    target = {
        "name": "AC input", "medium": "ac_power",
        "signal_type": "AC", "direction": "input",
    }
    report = evaluate_connection(component("pump"), source, component("drive"), target)
    assert report.status == "HOLD"
    assert any(check.rule_id == "PORT-EVIDENCE" and check.status == "HOLD" for check in report.checks)


def test_missing_critical_evidence_is_hold_not_pass():
    source = {
        "name": "output", "medium": "dc_power",
        "signal_type": "DC", "direction": "output", "polarity": "+",
    }
    target = {
        "name": "input", "medium": "dc_power",
        "signal_type": "DC", "direction": "input", "polarity": "+",
    }
    report = evaluate_connection(component("A"), source, component("B"), target)
    assert report.status == "HOLD"
    assert any(check.status == "HOLD" for check in report.checks)


def test_partial_voltage_overlap_does_not_pass():
    source = {
        "name": "output", "medium": "dc_power", "signal_type": "DC",
        "direction": "output", "polarity": "+",
        "voltage_min_v": 10, "voltage_max_v": 30, "current_max_a": 20,
    }
    target = {
        "name": "input", "medium": "dc_power", "signal_type": "DC",
        "direction": "input", "polarity": "+",
        "voltage_min_v": 20, "voltage_max_v": 40, "current_max_a": 20,
    }
    report = evaluate_connection(
        component("generic-a"), source, component("generic-b"), target,
        {"voltage_v": 25, "current_a": 5},
    )
    assert report.status == "HOLD"


def test_ac_phase_mismatch_fails_with_verified_evidence():
    source = {
        "name": "AC out", "medium": "ac_power", "signal_type": "AC",
        "direction": "output", "voltage_min_v": 220, "voltage_max_v": 240,
        "frequency_min_hz": 49, "frequency_max_hz": 51, "phase_count": 3,
        **verified(),
    }
    target = {
        "name": "AC in", "medium": "ac_power", "signal_type": "AC",
        "direction": "input", "voltage_min_v": 220, "voltage_max_v": 240,
        "frequency_min_hz": 49, "frequency_max_hz": 51, "phase_count": 1,
        **verified(),
    }
    report = evaluate_connection(component("source"), source, component("load"), target)
    assert report.status == "FAIL"
    assert any(check.rule_id == "AC-PHASES" and check.status == "FAIL" for check in report.checks)
