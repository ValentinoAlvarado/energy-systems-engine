from energy_engine.compatibility.electrical import voltage_compatible
from energy_engine.compatibility.evaluator import classify

def test_voltage_window_compatibility():
    assert voltage_compatible(15, 25, 10, 30)
    assert not voltage_compatible(9, 25, 10, 30)

def test_unknown_critical_data_is_not_verifiable():
    result = classify([True], ["input_voltage_max"])
    assert result.status == "NOT_VERIFIABLE"