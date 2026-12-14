from __future__ import annotations

import pyarrow as pa

from apps.web.components.streamlit_tables import build_streamlit_dataframe


def test_mixed_engineering_values_are_rendered_as_arrow_safe_strings():
    rows = [
        {"Parámetro": "Material", "Valor": "Cobre flexible, clase 5; H1Z2Z2-K"},
        {"Parámetro": "Calibre", "Valor": "7 AWG"},
        {"Parámetro": "Longitud", "Valor": 0.5},
        {"Parámetro": "Portafusible", "Valor": "Blue Sea Systems 5191 o 2151"},
        {"Parámetro": "Aislado", "Valor": True},
        {"Parámetro": "Torque", "Valor": [50, 60]},
        {"Parámetro": "Referencia ausente", "Valor": None},
    ]

    frame = build_streamlit_dataframe(rows)

    assert frame["Valor"].tolist() == [
        "Cobre flexible, clase 5; H1Z2Z2-K",
        "7 AWG",
        "0.5",
        "Blue Sea Systems 5191 o 2151",
        "True",
        "[50, 60]",
        "—",
    ]
    value_type = pa.Table.from_pandas(frame, preserve_index=False).schema.field("Valor").type
    assert pa.types.is_string(value_type) or pa.types.is_large_string(value_type)


def test_other_dataframe_columns_keep_their_native_types():
    frame = build_streamlit_dataframe([
        {"Parámetro": "Corriente", "Valor": 100, "Estado": "VERIFIED"},
        {"Parámetro": "Tensión", "Valor": 12.8, "Estado": "VERIFIED"},
    ])

    assert frame["Valor"].dtype.name == "string"
    assert frame["Estado"].tolist() == ["VERIFIED", "VERIFIED"]
