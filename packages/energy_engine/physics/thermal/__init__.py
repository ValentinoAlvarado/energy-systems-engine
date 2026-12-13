"""OEM thermal and environmental operating-envelope models."""

from energy_engine.physics.thermal.derating import (
    check_environmental_limits,
    interpolate_oem_derating_curve,
    interpolate_oem_derating_surface,
)

__all__ = ["check_environmental_limits", "interpolate_oem_derating_curve", "interpolate_oem_derating_surface"]
