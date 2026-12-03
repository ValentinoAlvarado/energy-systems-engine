import numpy as np

def linear_observability_matrix(A: np.ndarray, H: np.ndarray) -> np.ndarray:
    """Construct [H; HA; ...; HA^(n-1)] for a linear state-space model."""
    n = A.shape[0]
    blocks = [H @ np.linalg.matrix_power(A, k) for k in range(n)]
    return np.vstack(blocks)