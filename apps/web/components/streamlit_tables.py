from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from typing import Any

import pandas as pd


def _format_mixed_display_value(value: Any) -> str:
    """Render heterogeneous engineering values as a stable display string."""
    if value is None:
        return "—"
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False, default=str)
    return str(value)


def build_streamlit_dataframe(
    rows: Iterable[Mapping[str, Any]],
    *,
    value_column: str = "Valor",
) -> pd.DataFrame:
    """Build a display-only DataFrame with Arrow-safe heterogeneous value cells.

    Engineering attributes may legitimately mix numbers, booleans, text and
    ranges/lists in the same column. Streamlit's Arrow conversion requires a
    consistent column type, so only the display column is normalized; source
    records and calculation inputs are left unchanged.
    """
    frame = pd.DataFrame(rows)
    if value_column in frame.columns:
        frame[value_column] = (
            frame[value_column]
            .map(_format_mixed_display_value)
            .astype("string")
        )
    return frame
