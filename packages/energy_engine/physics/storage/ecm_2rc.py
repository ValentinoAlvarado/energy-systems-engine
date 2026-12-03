def polarization_derivative(v_rc_v: float, current_a: float, resistance_ohm: float,
                             capacitance_f: float) -> float:
    if resistance_ohm <= 0 or capacitance_f <= 0:
        raise ValueError("R y C deben ser positivos")
    return -v_rc_v / (resistance_ohm * capacitance_f) + current_a / capacitance_f