def coulomb_counting_step(soc: float, current_a: float, delta_seconds: float,
                         capacity_ah: float, efficiency: float = 1.0) -> float:
    """Current positive on discharge. Explicit seconds-to-hours conversion."""
    if capacity_ah <= 0 or delta_seconds < 0 or not 0 <= efficiency <= 1:
        raise ValueError("Invalid capacity, time step or efficiency")
    next_soc = soc - (current_a * delta_seconds / 3600.0) / (capacity_ah * 1.0) * efficiency
    return min(1.0, max(0.0, next_soc))