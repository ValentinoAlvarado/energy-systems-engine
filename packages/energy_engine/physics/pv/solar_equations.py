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


def pv_dc_power_estimate(
    maximum_power_w: float,
    irradiance_w_m2: float,
    gamma_pmax_per_k: float,
    cell_temperature_c: float,
    pv_loss_factor: float,
) -> float:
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
    return (
        float(maximum_power_w)
        * (float(irradiance_w_m2) / 1000.0)
        * temperature_factor
        * float(pv_loss_factor)
    )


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
            ("maximum_power_w", "irradiance_w_m2", "temperature_coefficient_pmax_per_k",
             "cell_temperature_c", "pv_loss_factor"),
            lambda x: pv_dc_power_estimate(
                x["maximum_power_w"], x["irradiance_w_m2"],
                x["temperature_coefficient_pmax_per_k"], x["cell_temperature_c"],
                x["pv_loss_factor"],
            ),
            "pv_dc_power_estimate_w",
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
