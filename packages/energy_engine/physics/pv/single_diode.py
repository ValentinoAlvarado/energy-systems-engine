import math

def single_diode_residual(current_a: float, voltage_v: float, *, iph_a: float, is_a: float,
                          rs_ohm: float, rsh_ohm: float, ideality: float,
                          cells_series: int, temperature_k: float) -> float:
    """Residual of the single-diode equation; solve for current with a calibrated parameter set."""
    if min(ideality, cells_series, temperature_k, rsh_ohm) <= 0:
        raise ValueError("Ideality, Ns, temperature and Rsh must be positive")
    q, kb = 1.602176634e-19, 1.380649e-23
    exponent = q * (voltage_v + current_a * rs_ohm) / (ideality * kb * temperature_k * cells_series)
    if exponent > 700:
        raise OverflowError("Diodo exponencial fuera del rango numérico")
    return iph_a - is_a * math.expm1(exponent) - (voltage_v + current_a * rs_ohm) / rsh_ohm - current_a