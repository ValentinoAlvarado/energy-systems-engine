def inverter_efficiency(p_ac_w: float, p_dc_w: float) -> float:
    if p_dc_w <= 0 or p_ac_w < 0:
        raise ValueError("Invalid measured powers")
    return p_ac_w / p_dc_w