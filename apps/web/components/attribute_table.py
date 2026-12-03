import re

import streamlit as st

from energy_engine.selection.pv_selection import (
    PV_ATTRIBUTE_LABELS,
    PV_ATTRIBUTE_UNITS,
)


_GROUPS = {
    "Eléctricos": [
        "pv.maximum_power",
        "pv.maximum_power_voltage",
        "pv.maximum_power_current",
        "pv.open_circuit_voltage",
        "pv.short_circuit_current",
        "pv.maximum_system_voltage",
        "pv.maximum_series_fuse",
        "pv.power_tolerance",
        "pv.cell_efficiency",
    ],
    "Térmicos": [
        "pv.isc_temperature_coefficient",
        "pv.voc_temperature_coefficient",
        "pv.pmax_temperature_coefficient",
        "pv.noct",
    ],
    "Físicos y constructivos": [
        "pv.dimensions",
        "pv.weight",
        "pv.cell_technology",
        "pv.cell_count",
        "pv.connector_type",
        "pv.fire_class",
    ],
}


def _format_value(value: object) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def _format_candidate_value(candidate: dict) -> str:
    value = candidate.get("value")
    if (
        candidate.get("canonical_name") == "pv.power_tolerance"
        and "±" in str(candidate.get("original_value", ""))
        and isinstance(value, (int, float))
    ):
        return f"±{abs(float(value)):g}"
    return _format_value(value)


def _safe_key(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-") or "document"


def render_attribute_candidates(
    result: dict,
    document_key: str | None = None,
) -> None:
    """Display all extracted values in one readable, read-only specification sheet."""
    candidates = result.get("attribute_candidates", [])
    prefix = _safe_key(document_key or result.get("stored_name", "document"))
    by_name: dict[str, list[dict]] = {}
    for candidate in candidates:
        by_name.setdefault(candidate["canonical_name"], []).append(candidate)

    st.subheader("Especificaciones técnicas extraídas")
    st.caption(
        "Todos los valores reconocidos se muestran a continuación. "
        "Los campos no se pueden editar; la evidencia de origen se conserva."
    )

    if not candidates:
        st.warning(
            result.get(
                "extraction_message",
                "No se reconocieron atributos con el parser disponible.",
            )
        )
        return

    st.markdown(
        f"**{len(candidates)} valores extraídos** · "
        f"**{len(by_name)} atributos identificados**"
    )

    found_names = set(by_name)
    missing_names: list[str] = []

    for group_name, attribute_names in _GROUPS.items():
        group_candidates = [
            (name, candidate)
            for name in attribute_names
            for candidate in by_name.get(name, [])
        ]
        missing_names.extend(
            name for name in attribute_names if name not in found_names
        )
        st.markdown(f"#### {group_name} · {len(group_candidates)}/{len(attribute_names)}")
        header = st.columns([2.6, 1.4, 0.65, 1.5])
        header[0].markdown("**Parámetro**")
        header[1].markdown("**Valor**")
        header[2].markdown("**Unidad**")
        header[3].markdown("**Condición / origen**")

        if not group_candidates:
            st.caption("No se identificaron atributos de este grupo en el documento.")
            st.divider()
            continue

        for index, (canonical_name, candidate) in enumerate(group_candidates):
            provenance = candidate.get("provenance", {})
            label = PV_ATTRIBUTE_LABELS.get(canonical_name, canonical_name)
            unit = candidate.get("unit") or PV_ATTRIBUTE_UNITS.get(canonical_name, "—")
            condition = candidate.get("reference_condition") or "No indicada"
            page_number = provenance.get("page_number")
            origin = (
                f"{condition} · pág. {page_number}"
                if page_number is not None
                else condition
            )

            row = st.columns([2.6, 1.4, 0.65, 1.5])
            row[0].markdown(label)
            row[1].text_input(
                f"Valor de {label}",
                value=_format_candidate_value(candidate),
                disabled=True,
                label_visibility="collapsed",
                key=f"{prefix}-{canonical_name}-{index}-value",
            )
            row[2].markdown(unit)
            row[3].caption(origin)

            unit_basis = candidate.get("unit_basis")
            if unit_basis == "canonical_attribute_definition":
                st.caption(
                    f"{label}: unidad canónica asignada por el diccionario "
                    "del atributo; no aparece impresa junto al valor."
                )

            with st.expander(f"Evidencia · {label}", expanded=False):
                st.code(candidate.get("evidence_text") or "Sin texto de evidencia")
                st.json(provenance)

        st.divider()

    if missing_names:
        with st.expander(
            f"Atributos del catálogo no identificados en esta ficha ({len(missing_names)})",
            expanded=False,
        ):
            st.caption(
                "Estos campos no se encontraron mediante el parser actual. "
                "No se rellenan con valores estimados ni se consideran cero."
            )
            for name in missing_names:
                label = PV_ATTRIBUTE_LABELS.get(name, name)
                unit = PV_ATTRIBUTE_UNITS.get(name, "—")
                st.write(f"**{label}** · No identificado · {unit}")

    st.caption(
        "Estado global: candidatos documentales sin verificar. "
        "La extracción no certifica por sí sola prestaciones ni compatibilidad."
    )
