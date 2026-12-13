from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from energy_engine.catalog.registry import get_formulas
from energy_engine.physics.conductors.voltage_drop import evaluate_conductor_equation
from energy_engine.physics.conversion.solar_converters import evaluate_conversion_equation
from energy_engine.physics.pv.solar_equations import evaluate_pv_equation
from energy_engine.physics.storage.battery_equations import evaluate_battery_equation

_REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
_MODEL_CATALOG_PATH = _REPOSITORY_ROOT / "data" / "catalogs" / "equation_catalog.json"

_VERIFIED_STATES = {
    "VERIFIED_FROM_SOURCE",
    "OEM_VERIFIED",
    "VERIFIED_EXPERIMENTALLY",
    "MEASURED",
    "VERIFIED_NORMATIVE_SOURCE",
}
_NORMATIVE_FIELDS = (
    "jurisdiction",
    "standard",
    "edition",
    "clause_or_table",
    "document",
    "page",
)
_NORMATIVE_VARIABLES = {
    "pv_circuit_design_factor",
    "base_ampacity_a",
    "temperature_correction_factor",
    "grouping_correction_factor",
    "installation_correction_factor",
    "thermal_k_constant",
}

_INVERSE_TARGETS: dict[str, tuple[str, ...]] = {
    "EQ-PV-001": ("vmp_v", "imp_a"),
    "EQ-PV-002": ("ambient_temperature_c", "noct_c", "irradiance_w_m2"),
    "EQ-PV-003": ("voc_v", "temperature_coefficient_voc_per_k", "design_cell_temperature_c"),
    "EQ-PV-004": ("series_module_count", "voc_v", "temperature_coefficient_voc_per_k", "design_cell_temperature_c"),
    "EQ-PV-005": ("parallel_string_count", "isc_a", "temperature_coefficient_isc_per_k", "maximum_cell_temperature_c"),
    "EQ-PV-006": ("series_module_count", "parallel_string_count", "maximum_power_w", "irradiance_w_m2", "temperature_coefficient_pmax_per_k", "cell_temperature_c", "pv_loss_factor"),
    "EQ-PV-007": ("series_module_count", "vmp_v", "temperature_coefficient_vmp_per_k", "maximum_cell_temperature_c"),
    "EQ-PV-008": ("array_isc_a", "pv_circuit_design_factor"),
    "EQ-AC-001": ("ac_voltage_v", "rated_current_a", "power_factor"),
    "EQ-CABLE-001": ("conductor_cross_section_mm2",),
    "EQ-CABLE-002": ("operating_current_a", "resistance_per_km_ohm", "cable_length_m"),
    "EQ-CABLE-003": ("base_ampacity_a", "temperature_correction_factor", "grouping_correction_factor", "installation_correction_factor"),
    "EQ-CABLE-004": ("fault_current_a", "protection_clearing_time_s", "thermal_k_constant"),
    "EQ-LOAD-001": ("motor_rated_power_w", "motor_efficiency_pct"),
    "EQ-BAT-001": ("battery_voltage_nominal_v", "capacity_ah"),
    "EQ-BAT-002": ("nominal_energy_kwh", "depth_of_discharge_pct", "state_of_health_pct"),
    "EQ-BAT-003": ("battery_modules_series_count", "battery_strings_parallel_count", "battery_voltage_nominal_v", "capacity_ah"),
    "EQ-BAT-004": ("usable_energy_kwh", "inverter_efficiency_pct", "ac_load_power_w"),
    "EQ-MPPT-001": ("pv_dc_power_estimate_w", "mppt_efficiency_pct", "battery_charge_voltage_target_v"),
    "EQ-INV-001": ("inverter_continuous_power_w", "inverter_efficiency_pct", "dc_input_voltage_min_v"),
    "EQ-INV-002": ("inverter_surge_power_w", "inverter_surge_efficiency_pct", "dc_input_voltage_min_v"),
    "EQ-CABLE-005": ("conductor_cross_section_mm2",),
    "EQ-CABLE-006": ("conductor_cross_section_mm2",),
}


def get_equation_inventory() -> list[dict[str, Any]]:
    """Return every engineering formula registered in formula_catalog.json."""
    return [dict(item) for item in get_formulas()]


def get_model_inventory() -> list[dict[str, Any]]:
    """Return the complete six-domain physical-model catalogue."""
    if not _MODEL_CATALOG_PATH.is_file():
        return []
    with _MODEL_CATALOG_PATH.open("r", encoding="utf-8") as stream:
        payload = json.load(stream)
    domains = payload.get("domains", [])
    if not isinstance(domains, list):
        return []
    return [dict(domain) for domain in domains]


def get_inverse_targets(equation_id: str) -> tuple[str, ...]:
    """List the input variables that have explicit, reviewed inverse forms."""
    return _INVERSE_TARGETS.get(equation_id, ())


def _record(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict) and "value" in raw:
        return dict(raw)
    return {"value": raw, "verification_status": "USER_DECLARED"}


def _numeric_values(records: dict[str, Any]) -> dict[str, float]:
    result: dict[str, float] = {}
    for name, raw in records.items():
        item = _record(raw)
        value = item.get("value")
        if value is None or isinstance(value, bool):
            continue
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(numeric):
            result[name] = numeric
    return result


def _plain_values(records: dict[str, Any]) -> dict[str, Any]:
    """Unwrap values while preserving categorical inputs such as LAGGING/LEADING."""
    result: dict[str, Any] = {}
    for name, raw in records.items():
        value = _record(raw).get("value")
        if value is None or isinstance(value, bool):
            continue
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            result[name] = value
            continue
        if math.isfinite(numeric):
            result[name] = numeric
    return result


def _verification_rank(record: dict[str, Any]) -> int:
    status = str(record.get("verification_status", "UNKNOWN"))
    return {
        "VERIFIED_FROM_SOURCE": 5,
        "VERIFIED_NORMATIVE_SOURCE": 5,
        "OEM_VERIFIED": 5,
        "VERIFIED_EXPERIMENTALLY": 5,
        "MEASURED": 5,
        "CALCULATED_FROM_VERIFIED_INPUTS": 4,
        "INFERRED": 2,
        "USER_DECLARED_TARGET": 2,
        "USER_DECLARED": 1,
        "UNVERIFIED_CANDIDATE": 0,
        "UNKNOWN": 0,
    }.get(status, 0)


def _same_engineering_value(left: dict[str, Any], right: dict[str, Any]) -> bool:
    left_unit = str(left.get("unit") or "").strip().casefold()
    right_unit = str(right.get("unit") or "").strip().casefold()
    if left_unit != right_unit:
        return False

    left_value = left.get("value")
    right_value = right.get("value")
    if left_value is None or right_value is None:
        return False
    if isinstance(left_value, bool) or isinstance(right_value, bool):
        return left_value is right_value

    try:
        left_number = float(left_value)
        right_number = float(right_value)
    except (TypeError, ValueError):
        return left_value == right_value

    if not math.isfinite(left_number) or not math.isfinite(right_number):
        return False
    tolerance = max(1e-9, max(abs(left_number), abs(right_number)) * 1e-9)
    return abs(left_number - right_number) <= tolerance


def merge_design_inputs(
    component_values: dict[str, dict[str, Any]],
    manual_values: dict[str, dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Merge component/manual inputs without silently overriding disagreements.

    Equal values with equal units retain the strongest verification state and
    both provenance records. Conflicting values or units are blocked as HOLD.
    """
    merged = {key: dict(value) for key, value in component_values.items()}
    conflicts: list[dict[str, Any]] = []

    for variable_id, manual_record in manual_values.items():
        manual = dict(manual_record)
        component = merged.get(variable_id)
        if component is None:
            merged[variable_id] = manual
            continue
        if not _same_engineering_value(component, manual):
            conflict = {
                "variable_id": variable_id,
                "component_value": component.get("value"),
                "component_unit": component.get("unit"),
                "component_status": component.get("verification_status", "UNKNOWN"),
                "manual_value": manual.get("value"),
                "manual_unit": manual.get("unit"),
                "manual_status": manual.get("verification_status", "UNKNOWN"),
            }
            conflicts.append(conflict)
            merged[variable_id] = {
                "value": None,
                "unit": component.get("unit") or manual.get("unit"),
                "verification_status": "CONFLICT",
                "provenance": {"conflict": conflict},
            }
            continue

        preferred = (
            manual
            if _verification_rank(manual) > _verification_rank(component)
            else component
        )
        combined = dict(preferred)
        combined["alternate_sources"] = [
            {
                "verification_status": component.get("verification_status", "UNKNOWN"),
                "provenance": component.get("provenance", {}),
                "component_id": component.get("component_id"),
                "component": component.get("component"),
            },
            {
                "verification_status": manual.get("verification_status", "UNKNOWN"),
                "provenance": manual.get("provenance", {}),
                "record_type": manual.get("record_type"),
            },
        ]
        merged[variable_id] = combined

    return merged, conflicts


def _is_verified(records: dict[str, Any], variable_ids: tuple[str, ...] | list[str]) -> bool:
    for variable_id in variable_ids:
        item = _record(records[variable_id])
        state = item.get("verification_status", "USER_DECLARED")
        if state not in _VERIFIED_STATES:
            return False
    return True


def _normative_evidence_is_verified(
    records: dict[str, Any],
    variable_ids: tuple[str, ...] | list[str],
) -> bool:
    for variable_id in variable_ids:
        if variable_id not in _NORMATIVE_VARIABLES:
            continue
        item = _record(records.get(variable_id))
        if item.get("verification_status") != "VERIFIED_NORMATIVE_SOURCE":
            return False
        provenance = item.get("provenance") or {}
        if any(not provenance.get(field) for field in _NORMATIVE_FIELDS):
            return False
    return True


def _positive(value: float, label: str) -> float:
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{label} debe ser positivo.")
    return value


def _nonzero(value: float, label: str) -> float:
    if not math.isfinite(value) or abs(value) < 1e-12:
        raise ValueError(f"{label} no puede ser cero.")
    return value


def _fraction_from_percent(value: float, label: str) -> float:
    if not 0 < value <= 100:
        raise ValueError(f"{label} debe estar entre 0 y 100 %.")
    return value / 100.0


def _inverse_value(
    equation_id: str,
    solve_for: str,
    values: dict[str, Any],
) -> float:
    y = values[get_formula_output(equation_id)]
    v = dict(values)
    # Some inverse branches assign local variables before testing solve_for.
    # Supply a neutral placeholder for the unknown; the selected branch must
    # derive its value only from the remaining known inputs and the target.
    v.setdefault(solve_for, 1.0)
    if equation_id == "EQ-PV-001":
        return y / _positive(v["imp_a"], "Imp") if solve_for == "vmp_v" else y / _positive(v["vmp_v"], "Vmp")

    if equation_id == "EQ-PV-002":
        noct_delta = v["noct_c"] - 20.0
        irradiance = v["irradiance_w_m2"]
        ambient = v["ambient_temperature_c"]
        if solve_for == "ambient_temperature_c":
            return y - noct_delta * irradiance / 800.0
        if solve_for == "noct_c":
            return 20.0 + (y - ambient) * 800.0 / _nonzero(irradiance, "Irradiancia")
        return (y - ambient) * 800.0 / _nonzero(noct_delta, "NOCT - 20")

    if equation_id == "EQ-PV-003":
        voc = v["voc_v"]
        beta = v["temperature_coefficient_voc_per_k"]
        temperature = v["design_cell_temperature_c"]
        if solve_for == "voc_v":
            return y / _nonzero(1.0 + beta * (temperature - 25.0), "Factor térmico de Voc")
        if solve_for == "temperature_coefficient_voc_per_k":
            return (y / _positive(voc, "Voc") - 1.0) / _nonzero(temperature - 25.0, "T - 25")
        return 25.0 + (y / _positive(voc, "Voc") - 1.0) / _nonzero(beta, "Coeficiente beta Voc")

    if equation_id == "EQ-PV-004":
        ns = v["series_module_count"]
        voc = v["voc_v"]
        beta = v["temperature_coefficient_voc_per_k"]
        temperature = v["design_cell_temperature_c"]
        correction = 1.0 + beta * (temperature - 25.0)
        if solve_for == "series_module_count":
            return y / _positive(voc * correction, "Voc corregida")
        if solve_for == "voc_v":
            return y / _positive(ns * correction, "Ns por factor térmico")
        if solve_for == "temperature_coefficient_voc_per_k":
            return (y / _positive(ns * voc, "Ns por Voc") - 1.0) / _nonzero(temperature - 25.0, "T - 25")
        return 25.0 + (y / _positive(ns * voc, "Ns por Voc") - 1.0) / _nonzero(beta, "Coeficiente beta Voc")

    if equation_id == "EQ-PV-005":
        np = v["parallel_string_count"]
        isc = v["isc_a"]
        alpha = v["temperature_coefficient_isc_per_k"]
        temperature = v["maximum_cell_temperature_c"]
        correction = 1.0 + alpha * (temperature - 25.0)
        if solve_for == "parallel_string_count":
            return y / _positive(isc * correction, "Isc corregida")
        if solve_for == "isc_a":
            return y / _positive(np * correction, "Np por factor térmico")
        if solve_for == "temperature_coefficient_isc_per_k":
            return (y / _positive(np * isc, "Np por Isc") - 1.0) / _nonzero(temperature - 25.0, "T - 25")
        return 25.0 + (y / _positive(np * isc, "Np por Isc") - 1.0) / _nonzero(alpha, "Coeficiente alfa Isc")

    if equation_id == "EQ-PV-006":
        ns, np = v["series_module_count"], v["parallel_string_count"]
        pmax, irradiance = v["maximum_power_w"], v["irradiance_w_m2"]
        gamma, temperature, loss = (
            v["temperature_coefficient_pmax_per_k"],
            v["cell_temperature_c"],
            v["pv_loss_factor"],
        )
        common = _positive(pmax * (irradiance / 1000.0) * loss, "Pmax, irradiancia y pérdidas")
        thermal = 1.0 + gamma * (temperature - 25.0)
        if solve_for == "series_module_count":
            return y / _positive(np * common * thermal, "Np y factor de potencia")
        if solve_for == "parallel_string_count":
            return y / _positive(ns * common * thermal, "Ns y factor de potencia")
        if solve_for == "maximum_power_w":
            return y / _positive(ns * np * (irradiance / 1000.0) * thermal * loss, "Factor de arreglo")
        if solve_for == "irradiance_w_m2":
            return y * 1000.0 / _positive(ns * np * pmax * thermal * loss, "Factor de potencia")
        if solve_for == "temperature_coefficient_pmax_per_k":
            return (y / _positive(ns * np * pmax * (irradiance / 1000.0) * loss, "Factor de potencia") - 1.0) / _nonzero(temperature - 25.0, "Tcell - 25")
        if solve_for == "cell_temperature_c":
            return 25.0 + (y / _positive(ns * np * pmax * (irradiance / 1000.0) * loss, "Factor de potencia") - 1.0) / _nonzero(gamma, "Coeficiente gamma")
        return y / _positive(ns * np * pmax * (irradiance / 1000.0) * thermal, "Factor de potencia sin pérdidas")

    if equation_id == "EQ-PV-007":
        ns, vmp = v["series_module_count"], v["vmp_v"]
        beta, temperature = v["temperature_coefficient_vmp_per_k"], v["maximum_cell_temperature_c"]
        correction = 1.0 + beta * (temperature - 25.0)
        if solve_for == "series_module_count":
            return y / _positive(vmp * correction, "Vmp corregida")
        if solve_for == "vmp_v":
            return y / _positive(ns * correction, "Ns por factor térmico")
        if solve_for == "temperature_coefficient_vmp_per_k":
            return (y / _positive(ns * vmp, "Ns por Vmp") - 1.0) / _nonzero(temperature - 25.0, "T - 25")
        return 25.0 + (y / _positive(ns * vmp, "Ns por Vmp") - 1.0) / _nonzero(beta, "Coeficiente beta Vmp")

    if equation_id == "EQ-PV-008":
        return y / _positive(v["pv_circuit_design_factor"], "Factor normativo") if solve_for == "array_isc_a" else y / _positive(v["array_isc_a"], "Isc del arreglo")

    if equation_id == "EQ-AC-001":
        voltage, current, pf, phases = (
            v["ac_voltage_v"], v["rated_current_a"], v["power_factor"], int(v["phase_count"])
        )
        phase_factor = 1.0 if phases == 1 else math.sqrt(3.0) if phases == 3 else None
        if phase_factor is None:
            raise ValueError("EQ-AC-001 solo admite 1 o 3 fases equilibradas.")
        if solve_for == "ac_voltage_v":
            return y / _positive(phase_factor * current * pf, "I·PF")
        if solve_for == "rated_current_a":
            return y / _positive(phase_factor * voltage * pf, "V·PF")
        return y / _positive(phase_factor * voltage * current, "V·I")

    if equation_id == "EQ-CABLE-001":
        rho = v["conductor_resistivity_ohm_m"]
        alpha = v["conductor_temperature_coefficient_per_k"]
        tref, top = v["conductor_resistivity_reference_temperature_c"], v["conductor_operating_temperature_c"]
        rho_operating = rho * (1.0 + alpha * (top - tref))
        length, current, runs = v["cable_length_m"], v["design_current_a"], v["parallel_conductor_runs_per_pole"]
        if solve_for == "conductor_cross_section_mm2":
            return 2.0 * length * rho_operating * current * 1e6 / _positive(runs * y, "Paralelismo por caída objetivo")
        raise ValueError("La versión inversa de EQ-CABLE-001 despeja la sección del conductor.")

    if equation_id == "EQ-CABLE-002":
        current, resistance, length = v["operating_current_a"], v["resistance_per_km_ohm"], v["cable_length_m"]
        if solve_for == "operating_current_a":
            return math.sqrt(y / _positive(resistance * length / 1000.0, "Resistencia total"))
        if solve_for == "resistance_per_km_ohm":
            return y / _positive(current * current * length / 1000.0, "I² por longitud")
        return y * 1000.0 / _positive(current * current * resistance, "I²R por km")

    if equation_id == "EQ-CABLE-003":
        ampacity, kt, kg, ki = v["base_ampacity_a"], v["temperature_correction_factor"], v["grouping_correction_factor"], v["installation_correction_factor"]
        if solve_for == "base_ampacity_a":
            return y / _positive(kt * kg * ki, "Producto de factores")
        divisor = ampacity
        for name in ("temperature_correction_factor", "grouping_correction_factor", "installation_correction_factor"):
            if name != solve_for:
                divisor *= v[name]
        return y / _positive(divisor, "Ampacidad y factores restantes")

    if equation_id == "EQ-CABLE-004":
        fault, clearing, thermal_k = v["fault_current_a"], v["protection_clearing_time_s"], v["thermal_k_constant"]
        if solve_for == "fault_current_a":
            return y * thermal_k / math.sqrt(_positive(clearing, "Tiempo de despeje"))
        if solve_for == "protection_clearing_time_s":
            return (y * thermal_k / _positive(fault, "Corriente de falla")) ** 2
        return fault * math.sqrt(_positive(clearing, "Tiempo de despeje")) / _positive(y, "Sección mínima objetivo")

    if equation_id == "EQ-LOAD-001":
        power, efficiency = v["motor_rated_power_w"], v["motor_efficiency_pct"]
        fraction = _fraction_from_percent(efficiency, "Eficiencia del motor")
        if solve_for == "motor_rated_power_w":
            return y * fraction
        return power / _positive(y, "Potencia eléctrica de entrada") * 100.0

    if equation_id == "EQ-BAT-001":
        voltage, capacity = v["battery_voltage_nominal_v"], v["capacity_ah"]
        if solve_for == "battery_voltage_nominal_v":
            return y * 1000.0 / _positive(capacity, "Capacidad Ah")
        return y * 1000.0 / _positive(voltage, "Tensión nominal")

    if equation_id == "EQ-BAT-002":
        energy, dod, soh = v["nominal_energy_kwh"], v["depth_of_discharge_pct"], v["state_of_health_pct"]
        if solve_for == "nominal_energy_kwh":
            return y / _positive((dod / 100.0) * (soh / 100.0), "DoD·SOH")
        if solve_for == "depth_of_discharge_pct":
            return y * 10000.0 / _positive(energy * soh, "Energía nominal por SOH")
        return y * 10000.0 / _positive(energy * dod, "Energía nominal por DoD")

    if equation_id == "EQ-BAT-003":
        ns, np = v["battery_modules_series_count"], v["battery_strings_parallel_count"]
        voltage, capacity = v["battery_voltage_nominal_v"], v["capacity_ah"]
        common = voltage * capacity / 1000.0
        if solve_for == "battery_modules_series_count":
            return y / _positive(np * common, "Np por energía del módulo")
        if solve_for == "battery_strings_parallel_count":
            return y / _positive(ns * common, "Ns por energía del módulo")
        if solve_for == "battery_voltage_nominal_v":
            return y * 1000.0 / _positive(ns * np * capacity, "Cantidad por capacidad")
        return y * 1000.0 / _positive(ns * np * voltage, "Cantidad por tensión")

    if equation_id == "EQ-BAT-004":
        usable, efficiency, load = v["usable_energy_kwh"], v["inverter_efficiency_pct"], v["ac_load_power_w"]
        eta = _fraction_from_percent(efficiency, "Eficiencia del inversor")
        if solve_for == "usable_energy_kwh":
            return y * load / (1000.0 * eta)
        if solve_for == "inverter_efficiency_pct":
            return y * load / _positive(usable * 1000.0, "Energía utilizable") * 100.0
        return usable * 1000.0 * eta / _positive(y, "Autonomía objetivo")

    if equation_id == "EQ-MPPT-001":
        power, efficiency, voltage = v["pv_dc_power_estimate_w"], v["mppt_efficiency_pct"], v["battery_charge_voltage_target_v"]
        eta = _fraction_from_percent(efficiency, "Eficiencia MPPT")
        if solve_for == "pv_dc_power_estimate_w":
            return y * voltage / eta
        if solve_for == "mppt_efficiency_pct":
            return y * voltage / _positive(power, "Potencia FV") * 100.0
        return power * eta / _positive(y, "Corriente de carga objetivo")

    if equation_id in {"EQ-INV-001", "EQ-INV-002"}:
        power_name = "inverter_continuous_power_w" if equation_id == "EQ-INV-001" else "inverter_surge_power_w"
        efficiency_name = "inverter_efficiency_pct" if equation_id == "EQ-INV-001" else "inverter_surge_efficiency_pct"
        power, efficiency, voltage = v[power_name], v[efficiency_name], v["dc_input_voltage_min_v"]
        eta = _fraction_from_percent(efficiency, "Eficiencia del inversor")
        if solve_for == power_name:
            return y * eta * voltage
        if solve_for == efficiency_name:
            return power / _positive(y * voltage, "Corriente por tensión") * 100.0
        return power / _positive(y * eta, "Corriente por eficiencia")

    if equation_id in {"EQ-CABLE-005", "EQ-CABLE-006"}:
        rho = v["conductor_resistivity_ohm_m"]
        alpha = v["conductor_temperature_coefficient_per_k"]
        tref, top = v["conductor_resistivity_reference_temperature_c"], v["conductor_operating_temperature_c"]
        rho_operating = rho * (1.0 + alpha * (top - tref))
        length_km = v["cable_length_m"] / 1000.0
        current = v["design_current_a"]
        parallel = v["parallel_conductor_runs_per_pole"]
        pf = v["power_factor"]
        sin_phi = math.sqrt(max(0.0, 1.0 - pf * pf))
        sign = 1.0 if v["power_factor_characteristic"] == "LAGGING" else -1.0
        x_term = v["reactance_ohm_per_km"] * sin_phi * sign
        if equation_id == "EQ-CABLE-005":
            reactive_drop = current * length_km * x_term
            denominator = y - reactive_drop
            numerator = 2.0 * rho_operating * 1e9 * pf * current * length_km / parallel
        else:
            factor = math.sqrt(3.0)
            reactive_drop = factor * current * length_km * x_term
            denominator = y - reactive_drop
            numerator = factor * current * length_km * rho_operating * 1e9 * pf / parallel
        return numerator / _positive(denominator, "Caída disponible para el término resistivo")

    raise ValueError(f"No existe una inversión algebraica habilitada para {equation_id}.")


def get_formula_output(equation_id: str) -> str:
    formula = next((item for item in get_formulas() if item.get("id") == equation_id), None)
    if formula is None:
        raise KeyError(f"Ecuación desconocida: {equation_id}")
    return str(formula["output"])


def _forward_equation(equation_id: str, values: dict[str, float], records: dict[str, Any]) -> dict[str, Any]:
    formula = next((item for item in get_formulas() if item.get("id") == equation_id), None)
    if formula is None:
        return {"status": "HOLD", "reason": "Ecuación fuera del catálogo de diseño."}

    required = tuple(formula.get("inputs", []))
    if not _normative_evidence_is_verified(records, required):
        if any(name in _NORMATIVE_VARIABLES for name in required):
            return {
                "status": "HOLD",
                "reason": "La ecuación requiere evidencia normativa verificada (jurisdicción, norma, edición, cláusula/tabla, documento y página).",
            }

    try:
        if equation_id.startswith("EQ-PV-"):
            report = evaluate_pv_equation(equation_id, values)
        elif equation_id.startswith("EQ-BAT-"):
            report = evaluate_battery_equation(equation_id, values)
        elif equation_id.startswith(("EQ-MPPT-", "EQ-INV-")):
            report = evaluate_conversion_equation(equation_id, values)
        elif equation_id.startswith("EQ-CABLE-") and equation_id in {"EQ-CABLE-001", "EQ-CABLE-005", "EQ-CABLE-006"}:
            report = evaluate_conductor_equation(equation_id, values)
        elif equation_id == "EQ-AC-001":
            phases = int(values["phase_count"])
            if phases == 1:
                power = values["ac_voltage_v"] * values["rated_current_a"] * values["power_factor"]
            elif phases == 3:
                power = math.sqrt(3.0) * values["ac_voltage_v"] * values["rated_current_a"] * values["power_factor"]
            else:
                return {"status": "HOLD", "reason": "EQ-AC-001 solo admite una fase o tres fases equilibradas."}
            report = {"status": "PASS", "value": power, "output": "ac_active_power_w"}
        elif equation_id == "EQ-CABLE-002":
            total_resistance = values["resistance_per_km_ohm"] * values["cable_length_m"] / 1000.0
            report = {
                "status": "PASS",
                "value": values["operating_current_a"] ** 2 * total_resistance,
                "output": "cable_loss_w",
                "details": {"total_resistance_ohm": total_resistance},
            }
        elif equation_id == "EQ-CABLE-003":
            report = {
                "status": "PASS",
                "value": values["base_ampacity_a"] * values["temperature_correction_factor"] * values["grouping_correction_factor"] * values["installation_correction_factor"],
                "output": "corrected_ampacity_a",
            }
        elif equation_id == "EQ-CABLE-004":
            report = {
                "status": "PASS",
                "value": values["fault_current_a"] * math.sqrt(values["protection_clearing_time_s"]) / values["thermal_k_constant"],
                "output": "minimum_short_circuit_section_mm2",
            }
        elif equation_id == "EQ-LOAD-001":
            report = {
                "status": "PASS",
                "value": values["motor_rated_power_w"] / _fraction_from_percent(values["motor_efficiency_pct"], "Eficiencia del motor"),
                "output": "motor_input_power_w",
            }
        else:
            return {
                "status": "HOLD",
                "reason": "La ecuación está catalogada, pero su modelo ejecutable aún no está implementado o requiere una serie temporal/supuestos adicionales.",
            }
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        return {"status": "HOLD", "reason": f"{type(exc).__name__}: {exc}"}

    if report.get("status") == "HOLD":
        return report
    value = report.get("value")
    if value is None and report.get("checks") is not None:
        return {"status": report.get("status", "HOLD"), "details": report}
    if value is None:
        return {"status": "HOLD", "reason": report.get("error", "El evaluador no devolvió un valor numérico."), "details": report}

    result_status = "PASS" if _is_verified(records, required) else "CANDIDATE"
    return {
        "status": result_status,
        "value": float(value),
        "output": formula["output"],
        "details": report.get("details", report.get("checks")),
        "verification_basis": "All inputs verified" if result_status == "PASS" else "At least one input is user-declared or unverified",
    }


def solve_inverse_equation(
    equation_id: str,
    known_values: dict[str, Any],
    solve_for: str,
) -> dict[str, Any]:
    """Solve one explicit inverse form; inferred values never become OEM-verified."""
    formula = next((item for item in get_formulas() if item.get("id") == equation_id), None)
    if formula is None:
        return {"equation_id": equation_id, "status": "HOLD", "reason": "Ecuación desconocida."}
    output_id = str(formula["output"])
    if solve_for not in _INVERSE_TARGETS.get(equation_id, ()):
        return {"equation_id": equation_id, "status": "HOLD", "reason": "No existe despeje inverso habilitado para esa variable."}
    if output_id not in known_values:
        return {"equation_id": equation_id, "status": "HOLD", "reason": f"Falta el objetivo {output_id}."}

    input_ids = tuple(formula.get("inputs", []))
    missing = [name for name in input_ids if name != solve_for and name not in known_values]
    if missing:
        return {"equation_id": equation_id, "status": "HOLD", "missing": missing, "reason": "Faltan datos para un despeje único."}

    if any(name in _NORMATIVE_VARIABLES for name in input_ids):
        if not _normative_evidence_is_verified(known_values, input_ids):
            return {
                "equation_id": equation_id,
                "status": "HOLD",
                "reason": "El despeje depende de un dato normativo sin procedencia verificada completa.",
            }

    values = _plain_values(known_values)
    required_for_inverse = set(input_ids) - {solve_for}
    required_for_inverse.add(output_id)
    missing_numeric = sorted(name for name in required_for_inverse if name not in values)
    if missing_numeric:
        return {"equation_id": equation_id, "status": "HOLD", "missing": missing_numeric, "reason": "Faltan valores numéricos."}

    try:
        result = float(_inverse_value(equation_id, solve_for, values))
        if not math.isfinite(result):
            raise ValueError("El despeje produjo un valor no finito.")
        if solve_for in {"series_module_count", "parallel_string_count", "battery_modules_series_count", "battery_strings_parallel_count"} and result < 1:
            raise ValueError("El número calculado de módulos/strings debe ser al menos uno.")
        if solve_for.endswith("_pct") and not 0 <= result <= 100:
            raise ValueError("El resultado porcentual queda fuera de 0–100 %.")
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        return {"equation_id": equation_id, "status": "HOLD", "reason": f"{type(exc).__name__}: {exc}"}

    discrete = solve_for in {"series_module_count", "parallel_string_count", "battery_modules_series_count", "battery_strings_parallel_count"}
    result_record = {
        "value": result,
        "verification_status": "INFERRED",
        "unit": None,
        "provenance": {
            "method": "explicit_inverse_equation",
            "equation_id": equation_id,
            "equation_output": output_id,
            "inputs": sorted(required_for_inverse),
            "integer_candidates": (
                sorted({max(1, math.floor(result)), max(1, math.ceil(result))})
                if discrete else []
            ),
        },
    }
    return {
        "equation_id": equation_id,
        "status": "CANDIDATE",
        "solve_for": solve_for,
        "value": result,
        "value_record": result_record,
        "discrete_variable": discrete,
        "integer_candidate_ceiling": math.ceil(result) if discrete else None,
        "integer_candidates": (
            sorted({max(1, math.floor(result)), max(1, math.ceil(result))})
            if discrete else []
        ),
        "reason": (
            "Resultado inferido: no seleccionar automáticamente el redondeo. "
            "Evaluar los candidatos enteros contra todas las restricciones y volver a calcular."
        ),
    }


def run_inverse_design(
    known_values: dict[str, Any],
    inverse_targets: dict[str, str] | None = None,
    *,
    discrete_choices: dict[str, int] | None = None,
    max_iterations: int = 12,
) -> dict[str, Any]:
    """Propagate equations; discrete inverse variables require explicit integer choices."""
    values = {name: _record(raw) for name, raw in known_values.items()}
    targets = inverse_targets or {}
    selected_discrete = discrete_choices or {}
    formulas = get_formulas()
    results: dict[str, dict[str, Any]] = {}
    calculated: list[str] = []
    iterations = 0

    for iteration in range(max_iterations):
        iterations = iteration + 1
        changed = False
        for formula in formulas:
            equation_id = str(formula["id"])
            input_ids = tuple(formula.get("inputs", []))
            output_id = str(formula["output"])
            missing = [name for name in input_ids if name not in values or _record(values[name]).get("value") is None]
            numeric = _plain_values(values)

            if not missing:
                forward = _forward_equation(equation_id, numeric, values)
                if forward.get("status") in {"PASS", "CANDIDATE"} and forward.get("value") is not None:
                    computed = float(forward["value"])
                    inverse_trace = results.get(equation_id, {})
                    inverse_solve_for = inverse_trace.get("solve_for")
                    if output_id in values:
                        expected = _record(values[output_id]).get("value")
                        try:
                            expected_value = float(expected)
                            tolerance = max(1e-8, abs(computed) * 1e-5)
                            difference = abs(computed - expected_value)
                            check = "PASS" if difference <= tolerance and forward["status"] == "PASS" else (
                                "CANDIDATE" if difference <= tolerance else (
                                    "FAIL" if forward["status"] == "PASS" else "CANDIDATE_MISMATCH"
                                )
                            )
                            results[equation_id] = {
                                "equation_id": equation_id,
                                "title": formula["title"],
                                "status": check,
                                "output": output_id,
                                "value": computed,
                                "target_value": expected_value,
                                "difference": difference,
                                "solve_for": inverse_solve_for,
                                "inverse_value": inverse_trace.get("value") if inverse_solve_for else None,
                                "integer_candidates": inverse_trace.get("integer_candidates", []),
                                "selected_integer_value": inverse_trace.get("selected_integer_value"),
                                "inverse_provenance": (
                                    inverse_trace.get("value_record", {}).get("provenance", {})
                                    if inverse_solve_for else {}
                                ),
                                "reason": "Recalculo directo tras el despeje inverso; la diferencia se compara contra el objetivo declarado.",
                            }
                        except (TypeError, ValueError):
                            results[equation_id] = {"equation_id": equation_id, "title": formula["title"], **forward}
                    else:
                        verified = forward["status"] == "PASS"
                        values[output_id] = {
                            "value": computed,
                            "verification_status": "CALCULATED_FROM_VERIFIED_INPUTS" if verified else "CALCULATED_FROM_CANDIDATE_INPUTS",
                            "unit": None,
                            "provenance": {"method": "forward_equation", "equation_id": equation_id},
                        }
                        calculated.append(output_id)
                        changed = True
                        results[equation_id] = {
                            "equation_id": equation_id,
                            "title": formula["title"],
                            "status": forward["status"],
                            "output": output_id,
                            "value": computed,
                            "reason": forward.get("verification_basis", ""),
                        }
                else:
                    results[equation_id] = {
                        "equation_id": equation_id,
                        "title": formula["title"],
                        "status": forward.get("status", "HOLD"),
                        "output": output_id,
                        "reason": forward.get("reason", forward.get("error", "Ecuación no ejecutable con las condiciones actuales.")),
                    }
                continue

            if output_id not in values or _record(values[output_id]).get("value") is None:
                results[equation_id] = {
                    "equation_id": equation_id,
                    "title": formula["title"],
                    "status": "HOLD",
                    "output": output_id,
                    "missing": missing,
                    "reason": "Falta el objetivo de salida o datos de entrada.",
                }
                continue

            solve_for = targets.get(equation_id)
            if solve_for is None and len(missing) == 1:
                solve_for = missing[0]
            if solve_for not in missing:
                results[equation_id] = {
                    "equation_id": equation_id,
                    "title": formula["title"],
                    "status": "HOLD",
                    "output": output_id,
                    "missing": missing,
                    "available_inverse_targets": list(get_inverse_targets(equation_id)),
                    "reason": "Hay varias incógnitas. Selecciona explícitamente cuál despejar.",
                }
                continue

            inverse = solve_inverse_equation(equation_id, values, solve_for)
            results[equation_id] = {
                "equation_id": equation_id,
                "title": formula["title"],
                **inverse,
            }
            if inverse.get("status") == "CANDIDATE":
                if inverse.get("discrete_variable"):
                    selected_integer = selected_discrete.get(equation_id)
                    valid_candidates = inverse.get("integer_candidates", [])
                    if selected_integer is None:
                        results[equation_id]["needs_discrete_choice"] = True
                        results[equation_id]["reason"] = (
                            "El despeje produce una cantidad discreta. Selecciona una alternativa "
                            "entera y vuelve a ejecutar antes de propagarla al resto del diseño."
                        )
                        continue
                    if isinstance(selected_integer, bool):
                        selected_numeric = math.nan
                    else:
                        try:
                            selected_numeric = float(selected_integer)
                        except (TypeError, ValueError):
                            selected_numeric = math.nan
                    if (
                        not math.isfinite(selected_numeric)
                        or not selected_numeric.is_integer()
                        or int(selected_numeric) not in valid_candidates
                    ):
                        results[equation_id]["status"] = "HOLD"
                        results[equation_id]["reason"] = (
                            f"La elección {selected_integer} debe ser un entero incluido en "
                            f"las alternativas calculadas: {valid_candidates}."
                        )
                        continue
                    selected_integer = int(selected_numeric)
                    selected_record = dict(inverse["value_record"])
                    selected_record["value"] = selected_integer
                    selected_record["verification_status"] = "INFERRED_DISCRETE_CANDIDATE"
                    selected_provenance = dict(selected_record.get("provenance") or {})
                    selected_provenance["selected_integer_candidate"] = selected_integer
                    selected_provenance["algebraic_value_before_discretisation"] = inverse.get("value")
                    selected_record["provenance"] = selected_provenance
                    values[solve_for] = selected_record
                    results[equation_id]["selected_integer_value"] = selected_integer
                    results[equation_id]["needs_discrete_choice"] = False
                else:
                    values[solve_for] = inverse["value_record"]
                calculated.append(solve_for)
                changed = True

        if not changed:
            break

    ordered_results = [
        results.get(
            str(formula["id"]),
            {
                "equation_id": str(formula["id"]),
                "title": str(formula["title"]),
                "status": "HOLD",
                "output": str(formula["output"]),
                "missing": list(formula.get("inputs", [])),
                "reason": "No se ejecutó: faltan datos o no hay despeje disponible.",
            },
        )
        for formula in formulas
    ]
    calculated_unique = list(dict.fromkeys(calculated))
    pending_discrete = [
        item["equation_id"]
        for item in ordered_results
        if item.get("needs_discrete_choice")
    ]
    overall_status = (
        "INCOMPLETE_DISCRETE_DECISIONS" if pending_discrete
        else "COMPLETED_WITH_HOLDS" if any(item.get("status") == "HOLD" for item in ordered_results)
        else "COMPLETED"
    )
    return {
        "status": overall_status,
        "pending_discrete_choices": pending_discrete,
        "iterations": iterations,
        "values": values,
        "calculated_variables": calculated_unique,
        "equations": ordered_results,
        "equation_count": len(formulas),
    }


def build_component_requirements(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Translate derived engineering quantities into downstream component requirements."""
    values = result.get("values", {})
    mappings = (
        ("pv_dc_power_estimate_w", "mppt_controller", "Potencia FV disponible en el punto de diseño", "W"),
        ("mppt_battery_charge_current_a", "mppt_controller", "Corriente de carga requerida", "A"),
        ("inverter_dc_current_continuous_a", "battery_cable_and_protection", "Corriente DC continua de descarga", "A"),
        ("inverter_dc_current_surge_a", "battery_cable_and_protection", "Corriente DC de surge", "A"),
        ("pv_design_current_a", "pv_protection_and_cable", "Corriente de diseño FV", "A"),
        ("corrected_ampacity_a", "cable", "Ampacidad corregida requerida", "A"),
        ("minimum_short_circuit_section_mm2", "cable", "Sección mínima por cortocircuito", "mm²"),
        ("conductor_cross_section_mm2", "cable", "Sección de conductor despejada", "mm²"),
        ("battery_bank_nominal_energy_kwh", "battery_bank", "Energía nominal de banco requerida/calculada", "kWh"),
    )
    requirements: list[dict[str, Any]] = []
    for variable_id, component, requirement, unit in mappings:
        raw = values.get(variable_id)
        if raw is None:
            continue
        item = _record(raw)
        if item.get("value") is None:
            continue
        requirements.append({
            "variable_id": variable_id,
            "component_to_select_or_verify": component,
            "requirement": requirement,
            "value": item["value"],
            "unit": item.get("unit") or unit,
            "verification_status": item.get("verification_status", "UNKNOWN"),
        })
    return requirements
