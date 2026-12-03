def voltage_compatible(source_v_min: float, source_v_max: float,
                       sink_v_min: float, sink_v_max: float) -> bool:
    return source_v_min >= sink_v_min and source_v_max <= sink_v_max