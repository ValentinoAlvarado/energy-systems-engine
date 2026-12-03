import numpy as np

def build_attribute_matrix(rows: list[dict[str, float]], columns: list[str]) -> np.ndarray:
    """NaN means unknown; it is never silently converted to zero."""
    return np.array([[row.get(column, np.nan) for column in columns] for row in rows], dtype=float)