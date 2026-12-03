import numpy as np

def coverage_matrix(requirements: list[str], component_capabilities: list[set[str]]) -> np.ndarray:
    return np.array([[1 if req in caps else 0 for caps in component_capabilities]
                     for req in requirements], dtype=np.int8)