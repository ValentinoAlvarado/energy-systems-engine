def dc_bus_voltage_derivative(power_in_w: float, power_out_w: float,
                              capacitance_f: float, voltage_v: float) -> float:
    if capacitance_f <= 0 or voltage_v <= 0:
        raise ValueError("Cdc y Vdc deben ser positivos")
    return (power_in_w - power_out_w) / (capacitance_f * voltage_v)