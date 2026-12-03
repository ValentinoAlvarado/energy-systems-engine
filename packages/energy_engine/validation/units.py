class UnitValidationError(ValueError):
    """Raised when an attribute unit is outside the supported vocabulary."""


SUPPORTED_UNITS = {
    "V", "kV", "mV", "A", "mA", "W", "kW", "mW",
    "Wh", "Ah", "Hz", "s", "C", "K", "degC", "°C",
    "ohm", "F", "H", "W/m2", "1/K", "%", "%/°C",
    "kg", "mm", "cells",
}


def validate_unit(unit: str | None) -> None:
    if unit is not None and unit not in SUPPORTED_UNITS:
        raise UnitValidationError(f"Unidad no reconocida: {unit}")
