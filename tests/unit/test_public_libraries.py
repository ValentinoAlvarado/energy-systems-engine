import pandas as pd

from energy_engine.catalog.public_libraries import (
    PUBLIC_COMPONENT_LIBRARIES,
    normalize_public_component_record,
    search_public_component_frame,
)


def test_public_cec_pv_record_maps_nameplate_and_temperature_coefficients():
    raw = {
        "Name": "Example Solar ES-400M",
        "Manufacturer": "Example Solar",
        "Technology": "Mono-c-Si",
        "Bifacial": 0,
        "STC": 400,
        "PTC": 365,
        "A_c": 1.9,
        "Length": 1.72,
        "Width": 1.10,
        "N_s": 108,
        "I_sc_ref": 13.7,
        "V_oc_ref": 36.8,
        "I_mp_ref": 13.0,
        "V_mp_ref": 30.8,
        "alpha_sc": 0.005,
        "beta_oc": -0.11,
        "T_NOCT": 45,
        "gamma_pmp": -0.35,
        "Version": "2026.7.3",
        "Date": "6/23/2026",
    }

    record = normalize_public_component_record("cec_pv_modules", raw)
    attributes = {item["name"]: item for item in record["attributes"]}

    assert record["component_type_id"] == "pv_module"
    assert record["manufacturer"] == "Example Solar"
    assert record["model"] == "Example Solar ES-400M"
    assert record["record_status"] == "PUBLIC_DATABASE_CANDIDATE"
    assert attributes["maximum_power_w"]["value"] == 400
    assert attributes["vmp_v"]["value"] == 30.8
    assert attributes["imp_a"]["value"] == 13.0
    assert attributes["temperature_coefficient_voc_absolute_v_per_k"]["unit"] == "V/K"
    assert attributes["temperature_coefficient_isc_absolute_a_per_k"]["unit"] == "A/K"
    assert attributes["temperature_coefficient_pmax_per_k"]["value"] == -0.0035
    assert attributes["ptc_power_w"]["value"] == 365
    assert attributes["maximum_power_w"]["verification_status"] == "PUBLIC_DATABASE_CANDIDATE"
    assert record["provenance"]["retrieval_requires_api_key"] is False


def test_public_cec_inverter_is_not_misrepresented_as_off_grid_oem_approval():
    raw = {
        "Name": "Example Power: GridMax 5K {240V}",
        "Vac": 240,
        "Pso": 18.0,
        "Paco": 5000,
        "Pdco": 5200,
        "Vdco": 350,
        "Pnt": 1.5,
        "Vdcmax": 600,
        "Idcmax": 18.0,
        "Mppt_low": 200,
        "Mppt_high": 500,
        "CEC_Date": "2026-01-01",
        "CEC_hybrid": "N",
    }

    record = normalize_public_component_record("cec_inverters", raw)
    attributes = {item["name"]: item for item in record["attributes"]}

    assert record["component_type_id"] == "inverter"
    assert record["manufacturer"] == "Example Power"
    assert attributes["ac_output_power_w"]["value"] == 5000
    assert attributes["dc_input_voltage_nominal_v"]["value"] == 350
    assert attributes["dc_input_voltage_max_v"]["value"] == 600
    assert attributes["dc_input_current_max_a"]["value"] == 18.0
    assert attributes["mppt_voltage_min_v"]["value"] == 200
    assert attributes["mppt_voltage_max_v"]["value"] == 500
    assert attributes["cec_hybrid_model"]["value"] is False
    assert "grid-connected" in record["application_scope"]
    assert all(
        item["verification_status"] == "PUBLIC_DATABASE_CANDIDATE"
        for item in record["attributes"]
    )


def test_public_library_search_matches_all_query_tokens_and_respects_limit():
    frame = pd.DataFrame([
        {"Name": "Trina Solar TSM-400DE09", "Manufacturer": "Trina Solar", "STC": 400},
        {"Name": "Trina Solar TSM-410DE09", "Manufacturer": "Trina Solar", "STC": 410},
        {"Name": "Canadian Solar CS6R-410", "Manufacturer": "Canadian Solar", "STC": 410},
    ])

    results = search_public_component_frame(
        "cec_pv_modules",
        frame,
        "Trina 410",
        limit=1,
    )

    assert len(results) == 1
    assert results[0]["model"] == "Trina Solar TSM-410DE09"


def test_public_library_requires_a_meaningful_query_and_known_source():
    frame = pd.DataFrame([{"Name": "Trina 400", "Manufacturer": "Trina"}])

    try:
        search_public_component_frame("cec_pv_modules", frame, "T", limit=10)
    except ValueError as exc:
        assert "dos caracteres" in str(exc)
    else:
        raise AssertionError("A one-character query must be rejected.")

    try:
        normalize_public_component_record("unknown", {"Name": "Model"})
    except KeyError:
        pass
    else:
        raise AssertionError("Unknown public source must be rejected.")


def test_public_source_registry_is_explicit_and_does_not_require_api_secrets():
    assert set(PUBLIC_COMPONENT_LIBRARIES) == {"cec_pv_modules", "cec_inverters"}
    assert all(
        item["source_url"].startswith("https://raw.githubusercontent.com/")
        for item in PUBLIC_COMPONENT_LIBRARIES.values()
    )
    assert all(item["record_count_snapshot"] > 1000 for item in PUBLIC_COMPONENT_LIBRARIES.values())
