def power_balance_residual(generation_w: float, battery_discharge_w: float,
                           battery_charge_w: float, load_w: float, losses_w: float) -> float:
    return generation_w + battery_discharge_w - battery_charge_w - load_w - losses_w