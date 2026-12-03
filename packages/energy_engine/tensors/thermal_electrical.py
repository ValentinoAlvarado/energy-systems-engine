import numpy as np

def thermal_electrical_interaction(converter_efficiency: np.ndarray,
                                   storage_efficiency: np.ndarray) -> np.ndarray:
    """Outer product over converter, storage candidate and environment index."""
    if converter_efficiency.ndim != 2 or storage_efficiency.ndim != 2:
        raise ValueError("Inputs must be [component, condition] matrices")
    if converter_efficiency.shape[1] != storage_efficiency.shape[1]:
        raise ValueError("Both matrices must use the same environmental conditions")
    return converter_efficiency[:, None, :] * storage_efficiency[None, :, :]