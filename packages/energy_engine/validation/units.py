class UnitValidationError(ValueError):
    pass

SUPPORTED_UNITS = {"V", "A", "W", "Wh", "Ah", "Hz", "s", "C", "K", "degC", "ohm", "F", "H", "W/m2"}

def validate_unit(unit: str | None) -> None:
    if unit is not None and unit not in SUPPORTED_UNITS:
        raise UnitValidationError(f"Unidad no reconocida: {unit}")