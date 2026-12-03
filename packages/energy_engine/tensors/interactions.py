import numpy as np

def validate_interaction_tensor(tensor: np.ndarray, expected_order: int = 3) -> None:
    if tensor.ndim != expected_order:
        raise ValueError(f"Expected tensor order {expected_order}, got {tensor.ndim}")