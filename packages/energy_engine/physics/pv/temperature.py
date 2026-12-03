def temperature_corrected_voc(voc_stc_v: float, beta_voc_per_c: float, cell_temp_c: float,
                              reference_temp_c: float = 25.0) -> float:
    return voc_stc_v * (1.0 + beta_voc_per_c * (cell_temp_c - reference_temp_c))