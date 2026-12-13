"""Electrical conductor resistance, voltage-change, ampacity and protection models."""

from energy_engine.physics.conductors.ampacity import (
    check_conductor_overload_coordination,
    corrected_ampacity,
    evaluate_conductor_candidate,
    rank_conductor_candidates,
)
from energy_engine.physics.conductors.voltage_drop import (
    calculate_ac_voltage_change,
    calculate_dc_voltage_drop,
    evaluate_conductor_equation,
    resistivity_at_temperature,
)

__all__ = [
    "calculate_ac_voltage_change", "calculate_dc_voltage_drop",
    "evaluate_conductor_equation", "resistivity_at_temperature",
    "check_conductor_overload_coordination", "corrected_ampacity",
    "evaluate_conductor_candidate", "rank_conductor_candidates",
]
