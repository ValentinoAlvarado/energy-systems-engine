import numpy as np

def rmse(measured: np.ndarray, predicted: np.ndarray) -> float:
    if measured.shape != predicted.shape or measured.size == 0:
        raise ValueError("Arrays must have equal non-zero shape")
    return float(np.sqrt(np.mean((measured - predicted) ** 2)))