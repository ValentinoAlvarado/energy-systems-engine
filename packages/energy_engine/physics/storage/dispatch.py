from __future__ import annotations

import math
from typing import Any


class BatteryDispatchError(ValueError):
    """Invalid battery profile, SOC boundary, efficiency or dynamic model input."""


def _finite(name: str, value: Any) -> float:
    if isinstance(value, bool):
        raise BatteryDispatchError(f"{name} must be finite")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise BatteryDispatchError(f"{name} must be finite") from exc
    if not math.isfinite(number):
        raise BatteryDispatchError(f"{name} must be finite")
    return number


def _positive(name: str, value: Any) -> float:
    number = _finite(name, value)
    if number <= 0:
        raise BatteryDispatchError(f"{name} must be greater than zero")
    return number


def _fraction_pct(name: str, value: Any, *, allow_zero: bool = True) -> float:
    number = _finite(name, value)
    lower_ok = number >= 0 if allow_zero else number > 0
    if not lower_ok or number > 100:
        raise BatteryDispatchError(f"{name} must be in {'[0, 100]' if allow_zero else '(0, 100]'} percent")
    return number / 100.0


def simulate_battery_dispatch(
    *,
    profile: list[dict[str, float]],
    nominal_energy_kwh: float,
    initial_soc_pct: float,
    minimum_soc_pct: float,
    maximum_soc_pct: float,
    inverter_efficiency_pct: float,
    mppt_efficiency_pct: float,
    battery_charge_efficiency_pct: float,
    battery_discharge_efficiency_pct: float,
    battery_voltage_min_v: float,
    maximum_charge_current_a: float,
    maximum_discharge_current_a: float,
    engineering_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Chronological DC-bus energy balance for an off-grid PV-battery system.

    Each profile row contains duration_h, pv_dc_power_w, load_ac_power_w and
    optional dc_load_power_w. PV power is the available DC power at the MPPT
    input; MPPT/inverter/battery efficiencies are explicit. The model is an
    energy dispatch model, not an electrochemical or transient voltage model.
    Battery current is conservatively estimated at the supplied minimum bus
    voltage. It does not infer a BMS limit or assume ideal current sharing.
    """
    if not isinstance(profile, list) or not profile:
        raise BatteryDispatchError("profile must contain at least one time step")
    energy = _positive("nominal_energy_kwh", nominal_energy_kwh)
    soc0 = _fraction_pct("initial_soc_pct", initial_soc_pct)
    soc_min = _fraction_pct("minimum_soc_pct", minimum_soc_pct)
    soc_max = _fraction_pct("maximum_soc_pct", maximum_soc_pct)
    if not soc_min < soc_max:
        raise BatteryDispatchError("minimum_soc_pct must be lower than maximum_soc_pct")
    if not soc_min <= soc0 <= soc_max:
        raise BatteryDispatchError("initial_soc_pct must lie inside the allowed SOC interval")
    eta_inv = _fraction_pct("inverter_efficiency_pct", inverter_efficiency_pct, allow_zero=False)
    eta_mppt = _fraction_pct("mppt_efficiency_pct", mppt_efficiency_pct, allow_zero=False)
    eta_ch = _fraction_pct("battery_charge_efficiency_pct", battery_charge_efficiency_pct, allow_zero=False)
    eta_dis = _fraction_pct("battery_discharge_efficiency_pct", battery_discharge_efficiency_pct, allow_zero=False)
    v_min = _positive("battery_voltage_min_v", battery_voltage_min_v)
    i_ch_max = _positive("maximum_charge_current_a", maximum_charge_current_a)
    i_dis_max = _positive("maximum_discharge_current_a", maximum_discharge_current_a)

    stored_kwh = energy * soc0
    min_stored_kwh = energy * soc_min
    max_stored_kwh = energy * soc_max
    rows: list[dict[str, Any]] = []
    unmet_energy_kwh = 0.0
    curtailed_pv_energy_kwh = 0.0
    charged_energy_kwh = 0.0
    discharged_energy_kwh = 0.0
    peak_charge_current_a = 0.0
    peak_discharge_current_a = 0.0
    violations: list[str] = []

    for index, row in enumerate(profile):
        if not isinstance(row, dict):
            raise BatteryDispatchError(f"profile[{index}] must be an object")
        duration = _positive(f"profile[{index}].duration_h", row.get("duration_h"))
        pv = _finite(f"profile[{index}].pv_dc_power_w", row.get("pv_dc_power_w"))
        load_ac = _finite(f"profile[{index}].load_ac_power_w", row.get("load_ac_power_w"))
        load_dc = _finite(f"profile[{index}].dc_load_power_w", row.get("dc_load_power_w", 0.0))
        if min(pv, load_ac, load_dc) < 0:
            raise BatteryDispatchError(f"profile[{index}] power values cannot be negative")
        pv_at_bus_w = pv * eta_mppt
        ac_load_at_bus_w = load_ac / eta_inv
        net_dc_w = ac_load_at_bus_w + load_dc - pv_at_bus_w
        step_unmet_kwh = 0.0
        step_curtailed_kwh = 0.0
        step_charge_a = 0.0
        step_discharge_a = 0.0
        battery_dc_power_w = 0.0

        if net_dc_w > 0:
            requested_dc_power = net_dc_w
            max_dc_power = i_dis_max * v_min
            battery_dc_power_w = min(requested_dc_power, max_dc_power)
            step_discharge_a = battery_dc_power_w / v_min
            peak_discharge_current_a = max(peak_discharge_current_a, step_discharge_a)
            if requested_dc_power > max_dc_power:
                excess_w = requested_dc_power - max_dc_power
                step_unmet_kwh += excess_w * duration / 1000.0
                violations.append(f"Step {index}: discharge current/power limit exceeded.")
            dc_energy_from_battery = battery_dc_power_w * duration / (1000.0 * eta_dis)
            available_kwh = max(0.0, stored_kwh - min_stored_kwh)
            if dc_energy_from_battery > available_kwh:
                deliverable_dc_kwh = available_kwh * eta_dis
                deliverable_power_w = deliverable_dc_kwh * 1000.0 / duration
                step_unmet_kwh += max(0.0, battery_dc_power_w - deliverable_power_w) * duration / 1000.0
                dc_energy_from_battery = available_kwh
                violations.append(f"Step {index}: minimum SOC reached; load energy is unmet.")
            stored_kwh -= dc_energy_from_battery
            discharged_energy_kwh += dc_energy_from_battery
            unmet_energy_kwh += step_unmet_kwh
        elif net_dc_w < 0:
            surplus_dc_power = -net_dc_w
            max_charge_power = i_ch_max * v_min
            battery_dc_power_w = min(surplus_dc_power, max_charge_power)
            step_charge_a = battery_dc_power_w / v_min
            peak_charge_current_a = max(peak_charge_current_a, step_charge_a)
            if surplus_dc_power > max_charge_power:
                step_curtailed_kwh += (surplus_dc_power - max_charge_power) * duration / 1000.0
                # PV curtailment is a normal control action when the MPPT limits charge current;
                # report it as curtailed energy instead of declaring the load system infeasible.
            potential_stored_gain_kwh = battery_dc_power_w * duration * eta_ch / 1000.0
            headroom_kwh = max(0.0, max_stored_kwh - stored_kwh)
            actual_gain_kwh = min(potential_stored_gain_kwh, headroom_kwh)
            stored_kwh += actual_gain_kwh
            charged_energy_kwh += actual_gain_kwh
            step_curtailed_kwh += max(0.0, battery_dc_power_w * duration / 1000.0 - actual_gain_kwh / eta_ch)
            curtailed_pv_energy_kwh += step_curtailed_kwh
        rows.append({
            "step": index, "duration_h": duration, "pv_dc_power_w": pv,
            "pv_to_dc_bus_power_w": pv_at_bus_w, "load_ac_power_w": load_ac,
            "load_dc_power_w": load_dc, "load_to_dc_bus_power_w": ac_load_at_bus_w + load_dc,
            "net_dc_power_w_positive_means_discharge": net_dc_w,
            "battery_dc_power_w_positive_means_discharge": battery_dc_power_w,
            "battery_charge_current_a": step_charge_a, "battery_discharge_current_a": step_discharge_a,
            "unmet_load_energy_kwh": step_unmet_kwh, "curtailed_energy_kwh": step_curtailed_kwh,
            "soc_end_pct": stored_kwh / energy * 100.0,
        })

    evidence = engineering_evidence if isinstance(engineering_evidence, dict) else {}
    evidence_required = (
        "battery_mpn", "battery_datasheet_revision", "bms_limit_source",
        "inverter_efficiency_source", "mppt_efficiency_source", "load_profile_source",
        "reviewed_by_engineering", "reviewer_id", "review_date",
    )
    evidence_missing = [key for key in evidence_required if evidence.get(key) in (None, "")]
    if evidence.get("reviewed_by_engineering") is not True:
        evidence_missing.append("reviewed_by_engineering")
    calculation_status = "FAIL" if unmet_energy_kwh > 1e-9 else "WARNING" if curtailed_pv_energy_kwh > 1e-9 else "PASS"
    release_status = calculation_status if not evidence_missing else "HOLD"
    return {
        "calculation_status": calculation_status, "release_status": release_status,
        "minimum_soc_pct": min(item["soc_end_pct"] for item in rows) if rows else soc0 * 100.0,
        "final_soc_pct": stored_kwh / energy * 100.0, "nominal_energy_kwh": energy,
        "charged_energy_kwh": charged_energy_kwh, "discharged_energy_kwh": discharged_energy_kwh,
        "unmet_load_energy_kwh": unmet_energy_kwh, "curtailed_energy_kwh": curtailed_pv_energy_kwh,
        "peak_charge_current_a": peak_charge_current_a, "peak_discharge_current_a": peak_discharge_current_a,
        "steps": rows, "violations": violations, "missing_evidence": evidence_missing,
        "model_scope": "Time-step energy balance with explicit efficiencies and current caps; no electrochemical ageing, cell imbalance, dynamic voltage sag or thermal BMS model.",
    }


def simulate_battery_pulse_2rc(
    *,
    open_circuit_voltage_v: float,
    minimum_terminal_voltage_v: float,
    ohmic_resistance_ohm: float,
    branch_1_resistance_ohm: float,
    branch_1_capacitance_f: float,
    branch_2_resistance_ohm: float,
    branch_2_capacitance_f: float,
    current_profile: list[dict[str, float]],
    initial_branch_1_voltage_v: float = 0.0,
    initial_branch_2_voltage_v: float = 0.0,
) -> dict[str, Any]:
    """Simulate a Thevenin 2-RC battery pulse response using explicit ECM parameters.

    Positive current denotes discharge. Each row requires duration_s and current_a.
    OCV and ECM parameters must correspond to temperature, SOC, ageing and MPN.
    """
    voc = _positive("open_circuit_voltage_v", open_circuit_voltage_v)
    vmin = _positive("minimum_terminal_voltage_v", minimum_terminal_voltage_v)
    r0 = _positive("ohmic_resistance_ohm", ohmic_resistance_ohm)
    r1 = _positive("branch_1_resistance_ohm", branch_1_resistance_ohm)
    c1 = _positive("branch_1_capacitance_f", branch_1_capacitance_f)
    r2 = _positive("branch_2_resistance_ohm", branch_2_resistance_ohm)
    c2 = _positive("branch_2_capacitance_f", branch_2_capacitance_f)
    vrc1 = _finite("initial_branch_1_voltage_v", initial_branch_1_voltage_v)
    vrc2 = _finite("initial_branch_2_voltage_v", initial_branch_2_voltage_v)
    if not current_profile:
        raise BatteryDispatchError("current_profile cannot be empty")
    steps = []
    for index, row in enumerate(current_profile):
        duration = _positive(f"current_profile[{index}].duration_s", row.get("duration_s"))
        current = _finite(f"current_profile[{index}].current_a", row.get("current_a"))
        a1 = math.exp(-duration / (r1 * c1))
        a2 = math.exp(-duration / (r2 * c2))
        vrc1 = vrc1 * a1 + current * r1 * (1.0 - a1)
        vrc2 = vrc2 * a2 + current * r2 * (1.0 - a2)
        terminal = voc - current * r0 - vrc1 - vrc2
        steps.append({
            "step": index, "duration_s": duration, "current_a": current,
            "branch_1_polarization_v": vrc1, "branch_2_polarization_v": vrc2,
            "terminal_voltage_v": terminal, "status": "PASS" if terminal >= vmin else "FAIL",
        })
    status = "FAIL" if any(item["status"] == "FAIL" for item in steps) else "PASS"
    return {
        "calculation_status": status, "release_status": "HOLD",
        "minimum_terminal_voltage_v": min(item["terminal_voltage_v"] for item in steps),
        "minimum_allowed_terminal_voltage_v": vmin, "steps": steps,
        "model_scope": "Deterministic 2RC Thevenin pulse model; parameters must be identified/validated for SOC, temperature and ageing. It is not a cell safety certification or BMS substitute.",
        "release_reason": "ECM parameter identification, validation envelope and BMS protection coordination require OEM or test evidence.",
    }
