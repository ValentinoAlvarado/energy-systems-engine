from __future__ import annotations

from functools import lru_cache


class UnitConversionError(ValueError):
    """Raised when units are absent, unknown, or dimensionally incompatible."""


_ALIASES = {
    "°C": "degC",
    "deg C": "degC",
    "Celsius": "degC",
    "°F": "degF",
    "deg F": "degF",
    "Fahrenheit": "degF",
    "Ω": "ohm",
    "ohm": "ohm",
    "mΩ": "milliohm",
    "µΩ": "microohm",
    "m²": "m^2",
    "cm²": "cm^2",
    "mm²": "mm^2",
    "km²": "km^2",
    "m³": "m^3",
    "cm³": "cm^3",
    "mm³": "mm^3",
    "m³/s": "m^3/second",
    "m³/h": "m^3/hour",
    "m3/s": "m^3/second",
    "m3/h": "m^3/hour",
    "L/h": "liter/hour",
    "L/min": "liter/minute",
    "m/s": "meter/second",
    "km/h": "kilometer/hour",
    "rpm": "revolution/minute",
    "Wp": "watt",
    "kWp": "kilowatt",
    "MWp": "megawatt",
    "Wh": "watt_hour",
    "kWh": "kilowatt_hour",
    "MWh": "megawatt_hour",
    "Ah": "ampere_hour",
    "mAh": "milliampere_hour",
    "kAh": "kiloampere_hour",
}


@lru_cache(maxsize=1)
def _registry():
    try:
        import pint
    except ImportError as exc:
        raise UnitConversionError("Pint no está instalado; no se puede convertir unidades.") from exc
    return pint.UnitRegistry(autoconvert_offset_to_baseunit=True)


def convert_value(value: float, source_unit: str, target_unit: str) -> float:
    """Convert a scalar between dimensionally compatible units.

    No conversion is inferred when a unit is missing or unknown. Offset units
    such as Celsius/Fahrenheit are handled by Pint's affine conversions.
    """
    if not source_unit or not target_unit:
        raise UnitConversionError("Falta la unidad de origen o destino.")
    source = _ALIASES.get(str(source_unit).strip(), str(source_unit).strip())
    target = _ALIASES.get(str(target_unit).strip(), str(target_unit).strip())
    try:
        registry = _registry()
        quantity = float(value) * registry.parse_units(source)
        converted = quantity.to(registry.parse_units(target))
        return float(converted.magnitude)
    except UnitConversionError:
        raise
    except Exception as exc:
        raise UnitConversionError(
            f"No se puede convertir {source_unit!r} a {target_unit!r}: {exc}"
        ) from exc
