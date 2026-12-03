from energy_engine.physics.pv.temperature import temperature_corrected_voc

def test_csun165_cold_voc_example():
    # Example check only; replace coefficients and temperature bounds with OEM-verified data.
    value = temperature_corrected_voc(22.8, -0.0030, -10.0)
    assert value > 22.8