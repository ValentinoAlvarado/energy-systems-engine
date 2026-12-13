from __future__ import annotations

import hashlib
import math
import re
from typing import Any

import pandas as pd


CEC_PV_MODULES_URL = (
    "https://raw.githubusercontent.com/NatLabRockies/SAM/develop/"
    "deploy/libraries/CEC%20Modules.csv"
)
CEC_INVERTERS_URL = (
    "https://raw.githubusercontent.com/NatLabRockies/SAM/develop/"
    "deploy/libraries/CEC%20Inverters.csv"
)

PUBLIC_COMPONENT_LIBRARIES: dict[str, dict[str, Any]] = {
    "cec_pv_modules": {
        "label": "Módulos FV · CEC / NREL SAM",
        "component_type_id": "pv_module",
        "source_name": "National Laboratory of the Rockies · System Advisor Model · CEC Modules",
        "source_url": CEC_PV_MODULES_URL,
        "snapshot_version": "2026.7.3",
        "snapshot_date": "2026-06-23",
        "snapshot_modified": "2026-07-01",
        "record_count_snapshot": 21677,
        "scope": (
            "Modelos FV de la biblioteca de rendimiento CEC/SAM. Incluye parámetros "
            "STC, PTC y coeficientes del modelo; no representa todos los fabricantes "
            "ni sustituye la ficha OEM de la variante comercial."
        ),
    },
    "cec_inverters": {
        "label": "Inversores · CEC / NREL SAM",
        "component_type_id": "inverter",
        "source_name": "National Laboratory of the Rockies · System Advisor Model · CEC Inverters",
        "source_url": CEC_INVERTERS_URL,
        "snapshot_version": "SAM develop · biblioteca CEC",
        "snapshot_date": None,
        "snapshot_modified": "2026-07-01",
        "record_count_snapshot": 2343,
        "scope": (
            "Registros de parámetros del modelo de rendimiento CEC/SAM, principalmente "
            "inversores conectados a red. No equivale a un catálogo universal de "
            "inversores aislados ni demuestra compatibilidad con baterías."
        ),
    },
}

_LIBRARY_COLUMNS = {
    "cec_pv_modules": [
        "Name", "Manufacturer", "Technology", "Bifacial", "STC", "PTC",
        "A_c", "Length", "Width", "N_s", "I_sc_ref", "V_oc_ref",
        "I_mp_ref", "V_mp_ref", "alpha_sc", "beta_oc", "T_NOCT",
        "gamma_pmp", "Version", "Date",
    ],
    "cec_inverters": [
        "Name", "Vac", "Pso", "Paco", "Pdco", "Vdco", "Pnt",
        "Vdcmax", "Idcmax", "Mppt_low", "Mppt_high", "CEC_Date",
        "CEC_hybrid",
    ],
}


def load_public_component_library(library_id: str) -> pd.DataFrame:
    """Load an openly published SAM/CEC CSV. No API key or account is required."""
    if library_id not in PUBLIC_COMPONENT_LIBRARIES:
        raise KeyError(f"Unknown public component library: {library_id}")
    source_url = PUBLIC_COMPONENT_LIBRARIES[library_id]["source_url"]
    frame = pd.read_csv(
        source_url,
        skiprows=[1, 2],
        usecols=_LIBRARY_COLUMNS[library_id],
        low_memory=False,
    )
    frame = frame.dropna(subset=["Name"]).copy()
    frame["Name"] = frame["Name"].astype(str).str.strip()
    frame = frame[frame["Name"].ne("")]
    frame = frame.drop_duplicates(subset=["Name"], keep="last")
    return frame.reset_index(drop=True)


def _number(row: dict[str, Any], column: str) -> float | None:
    raw = row.get(column)
    if raw is None:
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _text(row: dict[str, Any], column: str) -> str | None:
    raw = row.get(column)
    if raw is None:
        return None
    try:
        if pd.isna(raw):
            return None
    except (TypeError, ValueError):
        pass
    value = str(raw).strip()
    return value or None


def _attribute(
    *,
    name: str,
    value: Any,
    unit: str,
    source_column: str,
    library: dict[str, Any],
    note: str,
    verification_status: str = "PUBLIC_DATABASE_CANDIDATE",
) -> dict[str, Any]:
    return {
        "name": name,
        "value": value,
        "unit": unit,
        "verification_status": verification_status,
        "provenance": {
            "source": library["source_name"],
            "source_url": library["source_url"],
            "source_version": library["snapshot_version"],
            "source_date": library.get("snapshot_date"),
            "source_column": source_column,
            "source_location": f"CSV column {source_column}",
            "note": note,
            "reviewed_by_engineering": False,
        },
    }


def normalize_public_component_record(
    library_id: str,
    raw_record: dict[str, Any],
) -> dict[str, Any]:
    """Convert one CEC/SAM row into the project's canonical component structure."""
    if library_id not in PUBLIC_COMPONENT_LIBRARIES:
        raise KeyError(f"Unknown public component library: {library_id}")
    library = PUBLIC_COMPONENT_LIBRARIES[library_id]
    name = _text(raw_record, "Name")
    if not name:
        raise ValueError("A public component record requires a non-empty Name.")

    attributes: list[dict[str, Any]] = []
    raw_snapshot = {
        key: value
        for key, value in raw_record.items()
        if value is not None and not (isinstance(value, float) and not math.isfinite(value))
    }

    if library_id == "cec_pv_modules":
        manufacturer = _text(raw_record, "Manufacturer")
        technology = _text(raw_record, "Technology")
        bifacial = _number(raw_record, "Bifacial")
        field_map = [
            ("maximum_power_w", "STC", "W", "Nameplate maximum power at STC."),
            ("vmp_v", "V_mp_ref", "V", "Voltage at maximum power at reference conditions."),
            ("imp_a", "I_mp_ref", "A", "Current at maximum power at reference conditions."),
            ("voc_v", "V_oc_ref", "V", "Open-circuit voltage at reference conditions."),
            ("isc_a", "I_sc_ref", "A", "Short-circuit current at reference conditions."),
            (
                "temperature_coefficient_isc_absolute_a_per_k",
                "alpha_sc", "A/K", "Absolute short-circuit current temperature coefficient.",
            ),
            (
                "temperature_coefficient_voc_absolute_v_per_k",
                "beta_oc", "V/K", "Absolute open-circuit voltage temperature coefficient.",
            ),
            ("noct_c", "T_NOCT", "°C", "Nominal operating cell temperature in the source model."),
            ("module_area_m2", "A_c", "m²", "Module area in the source model."),
            ("cell_count", "N_s", "—", "Number of cells in series."),
        ]
        for attribute_id, column, unit, note in field_map:
            value = _number(raw_record, column)
            if value is not None:
                attributes.append(_attribute(
                    name=attribute_id, value=value, unit=unit, source_column=column,
                    library=library, note=note,
                ))
        gamma_pmp = _number(raw_record, "gamma_pmp")
        if gamma_pmp is not None:
            # CEC stores gamma_pmp in %/K; the canonical attribute is 1/K.
            attributes.append(_attribute(
                name="temperature_coefficient_pmax_per_k",
                value=round(gamma_pmp / 100.0, 8),
                unit="1/K",
                source_column="gamma_pmp",
                library=library,
                note=(
                    f"Normalized from source value {gamma_pmp} %/K to 1/K "
                    "by dividing by 100. The raw value remains in source_catalog_attributes."
                ),
            ))
        length = _number(raw_record, "Length")
        width = _number(raw_record, "Width")
        if length is not None and width is not None:
            dimensions = f"{length * 1000:.1f} × {width * 1000:.1f} mm; thickness not supplied"
            attributes.append(_attribute(
                name="dimensions_mm", value=dimensions, unit="mm",
                source_column="Length,Width", library=library,
                note="Length and width converted from metres to millimetres; thickness is not supplied.",
            ))
        ptc = _number(raw_record, "PTC")
        if ptc is not None:
            attributes.append(_attribute(
                name="ptc_power_w", value=ptc, unit="W", source_column="PTC",
                library=library, note="PVUSA Test Conditions power; not interchangeable with STC Pmax.",
            ))
        technology = technology or "Technology not specified"
        bifacial_label = "Bifacial" if bifacial == 1 else "Monofacial" if bifacial == 0 else "Not specified"
        description = (
            f"{technology} · {bifacial_label} · public CEC/SAM performance-library record. "
            "Verify the exact commercial datasheet and revision before engineering approval."
        )
        technology_field = technology
        application_scope = "PV module performance model"
    else:
        manufacturer = name.split(":", 1)[0].strip() if ":" in name else None
        technology_field = "CEC/SAM inverter performance model"
        description = (
            "Public CEC/SAM inverter performance-model record. The library is primarily "
            "grid-connected; it does not establish off-grid, battery, surge or islanding capability."
        )
        application_scope = (
            "CEC grid-connected performance-model library; verify topology and exact OEM application."
        )
        field_map = [
            ("ac_voltage_v", "Vac", "V", "AC output voltage in the CEC performance model."),
            ("ac_output_power_w", "Paco", "W", "Maximum AC output power parameter Paco."),
            ("inverter_dc_power_at_max_ac_output_w", "Pdco", "W", "DC input power parameter at Paco."),
            ("dc_input_voltage_nominal_v", "Vdco", "V", "DC voltage parameter Vdco used by the CEC model."),
            ("dc_input_voltage_max_v", "Vdcmax", "V", "Maximum DC voltage parameter Vdcmax."),
            ("dc_input_current_max_a", "Idcmax", "A", "Maximum DC current parameter Idcmax."),
            ("mppt_voltage_min_v", "Mppt_low", "V", "Lower MPPT voltage parameter."),
            ("mppt_voltage_max_v", "Mppt_high", "V", "Upper MPPT voltage parameter."),
            ("inverter_standby_power_w", "Pso", "W", "Standby power parameter Pso."),
            ("inverter_night_tare_power_w", "Pnt", "W", "Night tare power parameter Pnt."),
        ]
        for attribute_id, column, unit, note in field_map:
            value = _number(raw_record, column)
            if value is not None:
                attributes.append(_attribute(
                    name=attribute_id, value=value, unit=unit, source_column=column,
                    library=library, note=note,
                ))
        hybrid_text = _text(raw_record, "CEC_hybrid")
        if hybrid_text is not None:
            hybrid_value = hybrid_text.upper() == "Y"
            attributes.append(_attribute(
                name="cec_hybrid_model", value=hybrid_value, unit="—",
                source_column="CEC_hybrid", library=library,
                note="CEC library hybrid classification; not a substitute for the OEM topology declaration.",
            ))

    identity = f"{library_id}|{name}".casefold()
    component_id = "PUBLIC:" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:20]
    return {
        "component_id": component_id,
        "category": library["component_type_id"],
        "component_type_id": library["component_type_id"],
        "manufacturer": manufacturer,
        "model": name,
        "technology": technology_field,
        "quantity": 1,
        "description": description,
        "attributes": attributes,
        "source_catalog_attributes": raw_snapshot,
        "record_status": "PUBLIC_DATABASE_CANDIDATE",
        "selection_status": "CANDIDATE",
        "application_scope": application_scope,
        "provenance": {
            "provider": library["source_name"],
            "catalog_source_id": library_id,
            "source_url": library["source_url"],
            "source_version": library["snapshot_version"],
            "source_snapshot_date": library.get("snapshot_date"),
            "source_modified": library.get("snapshot_modified"),
            "identity_field": "Name",
            "exact_oem_mpn_confirmed": False,
            "retrieval_requires_api_key": False,
        },
    }


def search_public_component_frame(
    library_id: str,
    frame: pd.DataFrame,
    query: str,
    *,
    limit: int = 30,
) -> list[dict[str, Any]]:
    """Search an already-loaded public data frame by manufacturer, model or text."""
    if library_id not in PUBLIC_COMPONENT_LIBRARIES:
        raise KeyError(f"Unknown public component library: {library_id}")
    query = str(query or "").strip()
    if len(query) < 2:
        raise ValueError("Introduce al menos dos caracteres para buscar en el catálogo público.")
    tokens = [token for token in re.split(r"\s+", query.casefold()) if token]
    searchable = (
        frame["Name"].fillna("").astype(str)
        if "Manufacturer" not in frame.columns
        else (
            frame["Name"].fillna("").astype(str)
            + " "
            + frame["Manufacturer"].fillna("").astype(str)
        )
    ).str.casefold()
    mask = pd.Series(True, index=frame.index)
    for token in tokens:
        mask &= searchable.str.contains(re.escape(token), regex=True, na=False)
    matches = frame.loc[mask].copy()
    if matches.empty:
        return []
    exact = matches["Name"].astype(str).str.casefold().eq(query.casefold())
    prefix = matches["Name"].astype(str).str.casefold().str.startswith(query.casefold())
    matches["_rank_exact"] = exact.astype(int)
    matches["_rank_prefix"] = prefix.astype(int)
    matches = matches.sort_values(
        ["_rank_exact", "_rank_prefix", "Name"],
        ascending=[False, False, True],
        kind="stable",
    ).head(max(1, min(int(limit), 100)))
    return [
        normalize_public_component_record(library_id, row.to_dict())
        for _, row in matches.drop(columns=["_rank_exact", "_rank_prefix"]).iterrows()
    ]
