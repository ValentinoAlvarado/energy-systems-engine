from __future__ import annotations

import math
from typing import Literal


class ConductorCalculationError(ValueError):
    """Invalid conductor geometry, material property or operating point."""


def _finite(**values: float) -> None:
    for name, value in values.items():
        try:
            valid = math.isfinite(float(value))
        except (TypeError, ValueError):
            valid = False
        if not valid:
            raise ConductorCalculationError(f"{name} must be a finite number")


def _positive(name: str, value: float) -> None:
    if float(value) <= 0:
        raise ConductorCalculationError(f"{name} must be greater than zero")


def _positive_integer(name: str, value: int) -> None:
    if isinstance(value, bool):
        raise ConductorCalculationError(f"{name} must be a positive integer")
    try:
        numeric = float(value)
    except (TypeError, ValueError) as exc:
        raise ConductorCalculationError(f"{name} must be a positive integer") from exc
    if not math.isfinite(numeric) or not numeric.is_integer() or numeric < 1:
        raise ConductorCalculationError(f"{name} must be a positive integer")


def resistivity_at_temperature(
    resistivity_ohm_m_at_reference: float,
    temperature_coefficient_per_k: float,
    reference_temperature_c: float,
    operating_temperature_c: float,
) -> float:
    """Apply a linear resistivity correction around its stated reference.

    The coefficient and reference temperature must come from the selected
    material/conductor source. No material defaults are embedded in this model.
    """
    _finite(
        resistivity_ohm_m_at_reference=resistivity_ohm_m_at_reference,
        temperature_coefficient_per_k=temperature_coefficient_per_k,
        reference_temperature_c=reference_temperature_c,
        operating_temperature_c=operating_temperature_c,
    )
    _positive("resistivity_ohm_m_at_reference", resistivity_ohm_m_at_reference)
    rho = float(resistivity_ohm_m_at_reference) * (
        1.0
        + float(temperature_coefficient_per_k)
        * (float(operating_temperature_c) - float(reference_temperature_c))
    )
    _positive("resistivity_at_operating_temperature", rho)
    return rho


def _conductor_resistance_ohm(
    *,
    resistivity_ohm_m: float,
    length_m: float,
    cross_section_mm2: float,
    parallel_runs: int,
    circuit_conductor_count: int,
) -> float:
    area_m2 = float(cross_section_mm2) * 1e-6
    resistance_one_conductor = (
        float(resistivity_ohm_m) * float(length_m) / area_m2
    )
    return (
        resistance_one_conductor
        * int(circuit_conductor_count)
        / int(parallel_runs)
    )


def calculate_dc_voltage_drop(
    *,
    resistivity_ohm_m_at_reference: float,
    temperature_coefficient_per_k: float,
    reference_temperature_c: float,
    operating_temperature_c: float,
    length_one_way_m: float,
    cross_section_mm2: float,
    current_a: float,
    parallel_runs_per_pole: int,
    nominal_voltage_v: float,
) -> dict:
    """Calculate DC two-wire voltage drop and resistive losses.

    length_one_way_m is the physical one-way route length. The model explicitly
    includes positive and negative conductors and assumes equal current sharing
    among the parallel runs installed per pole.
    """
    _finite(
        length_one_way_m=length_one_way_m,
        cross_section_mm2=cross_section_mm2,
        current_a=current_a,
        nominal_voltage_v=nominal_voltage_v,
    )
    _positive("length_one_way_m", length_one_way_m)
    _positive("cross_section_mm2", cross_section_mm2)
    _positive("nominal_voltage_v", nominal_voltage_v)
    if float(current_a) < 0:
        raise ConductorCalculationError("current_a cannot be negative")
    _positive_integer("parallel_runs_per_pole", parallel_runs_per_pole)

    rho = resistivity_at_temperature(
        resistivity_ohm_m_at_reference,
        temperature_coefficient_per_k,
        reference_temperature_c,
        operating_temperature_c,
    )
    resistance = _conductor_resistance_ohm(
        resistivity_ohm_m=rho,
        length_m=length_one_way_m,
        cross_section_mm2=cross_section_mm2,
        parallel_runs=parallel_runs_per_pole,
        circuit_conductor_count=2,
    )
    voltage_change = float(current_a) * resistance
    losses = float(current_a) ** 2 * resistance
    return {
        "system": "DC_TWO_WIRE",
        "resistivity_at_operating_temperature_ohm_m": rho,
        "circuit_resistance_ohm": resistance,
        "voltage_change_v": voltage_change,
        "voltage_change_pct": voltage_change / float(nominal_voltage_v) * 100.0,
        "resistive_losses_w": losses,
        "current_a": float(current_a),
        "length_one_way_m": float(length_one_way_m),
        "parallel_runs_per_pole": int(parallel_runs_per_pole),
    }


def calculate_ac_voltage_change(
    *,
    system: Literal["SINGLE_PHASE", "THREE_PHASE_BALANCED"],
    resistivity_ohm_m_at_reference: float,
    temperature_coefficient_per_k: float,
    reference_temperature_c: float,
    operating_temperature_c: float,
    length_one_way_m: float,
    cross_section_mm2: float,
    current_a: float,
    parallel_runs_per_phase: int,
    nominal_voltage_v: float,
    power_factor: float,
    power_factor_characteristic: Literal["LAGGING", "LEADING"],
    reactance_ohm_per_km: float,
) -> dict:
    """Calculate AC voltage change and conductor I²R losses.

    reactance_ohm_per_km is the effective reactance for the installed geometry:
    * SINGLE_PHASE: effective line-plus-return loop reactance per route km.
    * THREE_PHASE_BALANCED: effective per-phase reactance per route km.

    Parallel-run geometry and mutual coupling must already be reflected in that
    effective reactance. The model divides only the resistive component by the
    number of equal-sharing parallel conductors.
    """
    if system not in {"SINGLE_PHASE", "THREE_PHASE_BALANCED"}:
        raise ConductorCalculationError(
            "system must be SINGLE_PHASE or THREE_PHASE_BALANCED"
        )
    if power_factor_characteristic not in {"LAGGING", "LEADING"}:
        raise ConductorCalculationError(
            "power_factor_characteristic must be LAGGING or LEADING"
        )
    _finite(
        length_one_way_m=length_one_way_m,
        cross_section_mm2=cross_section_mm2,
        current_a=current_a,
        nominal_voltage_v=nominal_voltage_v,
        power_factor=power_factor,
        reactance_ohm_per_km=reactance_ohm_per_km,
    )
    _positive("length_one_way_m", length_one_way_m)
    _positive("cross_section_mm2", cross_section_mm2)
    _positive("nominal_voltage_v", nominal_voltage_v)
    if float(current_a) < 0:
        raise ConductorCalculationError("current_a cannot be negative")
    if not 0.0 < float(power_factor) <= 1.0:
        raise ConductorCalculationError(
            "power_factor must be greater than zero and at most one"
        )
    if float(reactance_ohm_per_km) < 0:
        raise ConductorCalculationError("reactance_ohm_per_km cannot be negative")
    _positive_integer("parallel_runs_per_phase", parallel_runs_per_phase)

    rho = resistivity_at_temperature(
        resistivity_ohm_m_at_reference,
        temperature_coefficient_per_k,
        reference_temperature_c,
        operating_temperature_c,
    )
    resistance_one_phase_one_run_ohm_km = (
        rho / (float(cross_section_mm2) * 1e-6) * 1000.0
    )
    resistance_phase_ohm_km = (
        resistance_one_phase_one_run_ohm_km / int(parallel_runs_per_phase)
    )

    pf = float(power_factor)
    sin_phi = math.sqrt(max(0.0, 1.0 - pf * pf))
    reactive_sign = 1.0 if power_factor_characteristic == "LAGGING" else -1.0
    reactive_term = (
        float(reactance_ohm_per_km) * sin_phi * reactive_sign
    )
    length_km = float(length_one_way_m) / 1000.0

    if system == "SINGLE_PHASE":
        # The resistance term includes line and return; X is supplied as loop X.
        resistance_loop_ohm_km = 2.0 * resistance_phase_ohm_km
        impedance_drop_term_ohm_per_km = (
            resistance_loop_ohm_km * pf + reactive_term
        )
        resistance_circuit_ohm = resistance_loop_ohm_km * length_km
        voltage_change = (
            float(current_a) * length_km * impedance_drop_term_ohm_per_km
        )
        resistive_losses = float(current_a) ** 2 * resistance_circuit_ohm
    else:
        # Balanced three-phase: nominal_voltage_v is line-to-line voltage.
        impedance_drop_term_ohm_per_km = (
            resistance_phase_ohm_km * pf + reactive_term
        )
        resistance_circuit_ohm = resistance_phase_ohm_km * length_km
        voltage_change = (
            math.sqrt(3.0)
            * float(current_a)
            * length_km
            * impedance_drop_term_ohm_per_km
        )
        resistive_losses = 3.0 * float(current_a) ** 2 * resistance_circuit_ohm

    return {
        "system": system,
        "resistivity_at_operating_temperature_ohm_m": rho,
        "resistance_phase_or_loop_ohm": resistance_circuit_ohm,
        "resistance_phase_ohm_km": resistance_phase_ohm_km,
        "voltage_change_v": voltage_change,
        "voltage_change_pct": voltage_change / float(nominal_voltage_v) * 100.0,
        "resistive_losses_w": resistive_losses,
        "current_a": float(current_a),
        "length_one_way_m": float(length_one_way_m),
        "parallel_runs_per_phase": int(parallel_runs_per_phase),
        "power_factor": pf,
        "power_factor_characteristic": power_factor_characteristic,
        "reactance_ohm_per_km_effective": float(reactance_ohm_per_km),
    }


def evaluate_conductor_equation(equation_id: str, values: dict) -> dict:
    """Execute a conductor voltage-change equation with all inputs explicit."""
    common_required = (
        "conductor_resistivity_ohm_m",
        "conductor_temperature_coefficient_per_k",
        "conductor_resistivity_reference_temperature_c",
        "conductor_operating_temperature_c",
        "cable_length_m",
        "conductor_cross_section_mm2",
        "parallel_conductor_runs_per_pole",
        "circuit_nominal_voltage_v",
    )
    equations = {
        "EQ-CABLE-001": (
            common_required + ("design_current_a",),
            lambda x: calculate_dc_voltage_drop(
                resistivity_ohm_m_at_reference=x["conductor_resistivity_ohm_m"],
                temperature_coefficient_per_k=x["conductor_temperature_coefficient_per_k"],
                reference_temperature_c=x["conductor_resistivity_reference_temperature_c"],
                operating_temperature_c=x["conductor_operating_temperature_c"],
                length_one_way_m=x["cable_length_m"],
                cross_section_mm2=x["conductor_cross_section_mm2"],
                current_a=x["design_current_a"],
                parallel_runs_per_pole=x["parallel_conductor_runs_per_pole"],
                nominal_voltage_v=x["circuit_nominal_voltage_v"],
            ),
            "dc_voltage_drop_v",
        ),
        "EQ-CABLE-005": (
            common_required + (
                "design_current_a",
                "power_factor",
                "power_factor_characteristic",
                "reactance_ohm_per_km",
            ),
            lambda x: calculate_ac_voltage_change(
                system="SINGLE_PHASE",
                resistivity_ohm_m_at_reference=x["conductor_resistivity_ohm_m"],
                temperature_coefficient_per_k=x["conductor_temperature_coefficient_per_k"],
                reference_temperature_c=x["conductor_resistivity_reference_temperature_c"],
                operating_temperature_c=x["conductor_operating_temperature_c"],
                length_one_way_m=x["cable_length_m"],
                cross_section_mm2=x["conductor_cross_section_mm2"],
                current_a=x["design_current_a"],
                parallel_runs_per_phase=x["parallel_conductor_runs_per_pole"],
                nominal_voltage_v=x["circuit_nominal_voltage_v"],
                power_factor=x["power_factor"],
                power_factor_characteristic=x["power_factor_characteristic"],
                reactance_ohm_per_km=x["reactance_ohm_per_km"],
            ),
            "ac_single_phase_voltage_change_v",
        ),
        "EQ-CABLE-006": (
            common_required + (
                "design_current_a",
                "power_factor",
                "power_factor_characteristic",
                "reactance_ohm_per_km",
            ),
            lambda x: calculate_ac_voltage_change(
                system="THREE_PHASE_BALANCED",
                resistivity_ohm_m_at_reference=x["conductor_resistivity_ohm_m"],
                temperature_coefficient_per_k= x["conductor_temperature_coefficient_per_k"],
                reference_temperature_c=x["conductor_resistivity_reference_temperature_c"],
                operating_temperature_c=x["conductor_operating_temperature_c"],
                length_one_way_m=x["cable_length_m"],
                cross_section_mm2=x["conductor_cross_section_mm2"],
                current_a=x["design_current_a"],
                parallel_runs_per_phase=x["parallel_conductor_runs_per_pole"],
                nominal_voltage_v=x["circuit_nominal_voltage_v"],
                power_factor=x["power_factor"],
                power_factor_characteristic=x["power_factor_characteristic"],
                reactance_ohm_per_km=x["reactance_ohm_per_km"],
            ),
            "ac_three_phase_voltage_change_v",
        ),
    }
    if equation_id not in equations:
        raise KeyError(f"Conductor equation is not implemented: {equation_id}")
    required, calculate, output_id = equations[equation_id]
    missing = [name for name in required if name not in values or values[name] is None]
    if missing:
        return {
            "equation_id": equation_id,
            "status": "HOLD",
            "missing": missing,
            "output": output_id,
            "value": None,
        }
    try:
        report = calculate(values)
    except (ConductorCalculationError, TypeError, ValueError, ZeroDivisionError) as exc:
        return {
            "equation_id": equation_id,
            "status": "HOLD",
            "missing": [],
            "output": output_id,
            "value": None,
            "error": f"{type(exc).__name__}: {exc}",
        }
    return {
        "equation_id": equation_id,
        "status": "PASS",
        "missing": [],
        "output": output_id,
        "value": report["voltage_change_v"],
        "inputs": {name: values[name] for name in required},
        "details": report,
    }
