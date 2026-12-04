from __future__ import annotations

import math
from typing import Any


class EquationInputError(ValueError):
    """Raised when a solar equation receives missing or physically invalid inputs."""


def _finite(**values: float) -> None:
    for name, value in values.items():
        if not math.isfinite(float(value)):
            raise EquationInputError(f"{name} must be finite")


def _positive(name: str, value: float) -> None:
    if float(value) <= 0:
        raise EquationInputError(f"{name} must be greater than zero")


def pv_mpp_power(vmp_v: float, imp_a: float) -> float:
    _finite(vmp_v=vmp_v, imp_a=imp_a)
    _positive("vmp_v", vmp_v)
    _positive("imp_a", imp_a)
    return float(vmp_v) * float(imp_a)


def pv_cell_temperature_noct(
    ambient_temperature_c: float,
    noct_c: float,
    irradiance_w_m2: float,
) -> float:
    _finite(
        ambient_temperature_c=ambient_temperature_c,
        noct_c=noct_c,
        irradiance_w_m2=irradiance_w_m2,
    )
    if irradiance_w_m2 < 0:
        raise EquationInputError("irradiance_w_m2 cannot be negative")
    return float(ambient_temperature_c) + (
        (float(noct_c) - 20.0) / 800.0
    ) * float(irradiance_w_m2)


def pv_voc_at_temperature(
    voc_stc_v: float,
    beta_voc_per_k: float,
    cell_temperature_c: float,
    reference_temperature_c: float = 25.0,
) -> float:
    _finite(
        voc_stc_v=voc_stc_v,
        beta_voc_per_k=beta_voc_per_k,
        cell_temperature_c=cell_temperature_c,
        reference_temperature_c=reference_temperature_c,
    )
    _positive("voc_stc_v", voc_stc_v)
    correction = 1.0 + float(beta_voc_per_k) * (
        float(cell_temperature_c) - float(reference_temperature_c)
    )
    if correction <= 0:
        raise EquationInputError("Temperature correction produces non-positive Voc")
    return float(voc_stc_v) * correction


def pv_string_voc_cold(
    series_module_count: int,
    voc_stc_v: float,
    beta_voc_per_k: float,
    design_cell_temperature_c: float,
) -> float:
    if isinstance(series_module_count, bool) or int(series_module_count) != series_module_count:
        raise EquationInputError("series_module_count must be an integer")
    if int(series_module_count) < 1:
        raise EquationInputError("series_module_count must be at least one")
    module_voc = pv_voc_at_temperature(
        voc_stc_v,
        beta_voc_per_k,
        design_cell_temperature_c,
    )
    return int(series_module_count) * module_voc


def pv_array_isc(
    parallel_string_count: int,
    isc_stc_a: float,
    alpha_isc_per_k: float,
    operating_cell_temperature_c: float,
) -> float:
    if isinstance(parallel_string_count, bool) or int(parallel_string_count) != parallel_string_count:
        raise EquationInputError("parallel_string_count must be an integer")
    if int(parallel_string_count) < 1:
        raise EquationInputError("parallel_string_count must be at least one")
    _finite(
        isc_stc_a=isc_stc_a,
        alpha_isc_per_k=alpha_isc_per_k,
        operating_cell_temperature_c=operating_cell_temperature_c,
    )
    _positive("isc_stc_a", isc_stc_a)
    correction = 1.0 + float(alpha_isc_per_k) * (
        float(operating_cell_temperature_c) - 25.0
    )
    if correction <= 0:
        raise EquationInputError("Temperature correction produces non-positive Isc")
    return int(parallel_string_count) * float(isc_stc_a) * correction


def _positive_integer(name: str, value: int) -> None:
    if isinstance(value, bool) or int(value) != value or int(value) < 1:
        raise EquationInputError(f"{name} must be a positive integer")


def pv_dc_power_estimate(
    series_module_count: int,
    parallel_string_count: int,
    maximum_power_w: float,
    irradiance_w_m2: float,
    gamma_pmax_per_k: float,
    cell_temperature_c: float,
    pv_loss_factor: float,
) -> float:
    """Estimate total array DC power; Ns and Np are explicit project inputs."""
    _positive_integer("series_module_count", series_module_count)
    _positive_integer("parallel_string_count", parallel_string_count)
    _finite(
        maximum_power_w=maximum_power_w,
        irradiance_w_m2=irradiance_w_m2,
        gamma_pmax_per_k=gamma_pmax_per_k,
        cell_temperature_c=cell_temperature_c,
        pv_loss_factor=pv_loss_factor,
    )
    _positive("maximum_power_w", maximum_power_w)
    if irradiance_w_m2 < 0:
        raise EquationInputError("irradiance_w_m2 cannot be negative")
    if not 0.0 <= float(pv_loss_factor) <= 1.0:
        raise EquationInputError("pv_loss_factor must be between zero and one")
    temperature_factor = 1.0 + float(gamma_pmax_per_k) * (
        float(cell_temperature_c) - 25.0
    )
    if temperature_factor <= 0:
        raise EquationInputError("Temperature correction produces non-positive power")
    module_count = int(series_module_count) * int(parallel_string_count)
    return (
        module_count
        * float(maximum_power_w)
        * (float(irradiance_w_m2) / 1000.0)
        * temperature_factor
        * float(pv_loss_factor)
    )


def pv_string_vmp_hot(
    series_module_count: int,
    vmp_stc_v: float,
    beta_vmp_per_k: float,
    maximum_cell_temperature_c: float,
) -> float:
    _positive_integer("series_module_count", series_module_count)
    _finite(
        vmp_stc_v=vmp_stc_v,
        beta_vmp_per_k=beta_vmp_per_k,
        maximum_cell_temperature_c=maximum_cell_temperature_c,
    )
    _positive("vmp_stc_v", vmp_stc_v)
    correction = 1.0 + float(beta_vmp_per_k) * (
        float(maximum_cell_temperature_c) - 25.0
    )
    if correction <= 0:
        raise EquationInputError("Temperature correction produces non-positive Vmp")
    return int(series_module_count) * float(vmp_stc_v) * correction


def pv_design_current_from_isc(array_isc_a: float, verified_standard_factor: float) -> float:
    """Apply a source-resolved project/code factor; never embeds a statutory constant."""
    _finite(array_isc_a=array_isc_a, verified_standard_factor=verified_standard_factor)
    _positive("array_isc_a", array_isc_a)
    _positive("verified_standard_factor", verified_standard_factor)
    return float(array_isc_a) * float(verified_standard_factor)


def normalize_pv_temperature_coefficient(
    value: float,
    source_unit: str,
    *,
    reference_value: float | None = None,
) -> float:
    """Convert a published relative or absolute coefficient to relative 1/K.

    Absolute units (V/K, A/K, W/K) require the matching STC reference value.
    Percentage units require division by 100. Unknown units are rejected.
    """
    _finite(value=value)
    unit = source_unit.strip().replace(" ", "").replace("°C", "K").casefold()
    if unit in {"1/k", "k^-1", "k-1"}:
        return float(value)
    if unit in {"%/k", "%k-1"}:
        return float(value) / 100.0
    absolute_reference_units = {
        "v/k": "voltage",
        "v/°c": "voltage",
        "v/ºc": "voltage",
        "a/k": "current",
        "a/°c": "current",
        "a/ºc": "current",
        "w/k": "power",
        "w/°c": "power",
        "w/ºc": "power",
    }
    if unit in absolute_reference_units:
        _positive("reference_value", reference_value if reference_value is not None else 0.0)
        return float(value) / float(reference_value)
    raise EquationInputError(f"Unsupported temperature coefficient unit: {source_unit}")


def evaluate_pv_equation(equation_id: str, values: dict[str, Any]) -> dict[str, Any]:
    """Execute implemented PV equations; never fill missing inputs with defaults."""
    equations = {
        "EQ-PV-001": (
            ("vmp_v", "imp_a"),
            lambda x: pv_mpp_power(x["vmp_v"], x["imp_a"]),
            "maximum_power_calculated_w",
        ),
        "EQ-PV-002": (
            ("ambient_temperature_c", "noct_c", "irradiance_w_m2"),
            lambda x: pv_cell_temperature_noct(
                x["ambient_temperature_c"], x["noct_c"], x["irradiance_w_m2"]
            ),
            "cell_temperature_c",
        ),
        "EQ-PV-003": (
            ("voc_v", "temperature_coefficient_voc_per_k", "design_cell_temperature_c"),
            lambda x: pv_voc_at_temperature(
                x["voc_v"], x["temperature_coefficient_voc_per_k"],
                x["design_cell_temperature_c"],
            ),
            "voc_v_at_temperature",
        ),
        "EQ-PV-004": (
            ("series_module_count", "voc_v", "temperature_coefficient_voc_per_k",
             "design_cell_temperature_c"),
            lambda x: pv_string_voc_cold(
                x["series_module_count"], x["voc_v"],
                x["temperature_coefficient_voc_per_k"], x["design_cell_temperature_c"],
            ),
            "string_voc_cold_v",
        ),
        "EQ-PV-005": (
            ("parallel_string_count", "isc_a", "temperature_coefficient_isc_per_k",
             "operating_cell_temperature_c"),
            lambda x: pv_array_isc(
                x["parallel_string_count"], x["isc_a"],
                x["temperature_coefficient_isc_per_k"], x["operating_cell_temperature_c"],
            ),
            "array_isc_a",
        ),
        "EQ-PV-006": (
            ("series_module_count", "parallel_string_count", "maximum_power_w",
             "irradiance_w_m2", "temperature_coefficient_pmax_per_k",
             "cell_temperature_c", "pv_loss_factor"),
            lambda x: pv_dc_power_estimate(
                x["series_module_count"], x["parallel_string_count"],
                x["maximum_power_w"], x["irradiance_w_m2"],
                x["temperature_coefficient_pmax_per_k"], x["cell_temperature_c"],
                x["pv_loss_factor"],
            ),
            "pv_dc_power_estimate_w",
        ),
        "EQ-PV-007": (
            ("series_module_count", "vmp_v", "temperature_coefficient_vmp_per_k",
             "maximum_cell_temperature_c"),
            lambda x: pv_string_vmp_hot(
                x["series_module_count"], x["vmp_v"],
                x["temperature_coefficient_vmp_per_k"], x["maximum_cell_temperature_c"],
            ),
            "string_vmp_hot_v",
        ),
        "EQ-PV-008": (
            ("array_isc_a", "pv_circuit_design_factor"),
            lambda x: pv_design_current_from_isc(
                x["array_isc_a"], x["pv_circuit_design_factor"]
            ),
            "pv_design_current_a",
        ),
    }
    if equation_id not in equations:
        raise KeyError(f"PV equation is not implemented: {equation_id}")
    required, function, output_id = equations[equation_id]
    missing = [key for key in required if key not in values or values[key] is None]
    if missing:
        return {
            "equation_id": equation_id,
            "status": "HOLD",
            "missing": missing,
            "output": output_id,
            "value": None,
        }
    result = float(function(values))
    return {
        "equation_id": equation_id,
        "status": "PASS",
        "missing": [],
        "output": output_id,
        "value": result,
        "inputs": {key: values[key] for key in required},
    }
