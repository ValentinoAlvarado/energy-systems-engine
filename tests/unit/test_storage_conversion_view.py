from apps.web.views.storage_conversion import (
    _attrs,
    _combine_limit_attributes,
    _validate_attribute_units,
)


def test_bess_oem_attribute_with_noncanonical_unit_is_demoted_to_hold():
    records = _validate_attribute_units([
        {
            "name": "battery_voltage_nominal_v",
            "value": 12.8,
            "unit": "mV",
            "verification_status": "VERIFIED_FROM_SOURCE",
        },
        {
            "name": "capacity_ah",
            "value": 100,
            "unit": "Ah",
            "verification_status": "VERIFIED_FROM_SOURCE",
        },
    ])
    assert records[0]["verification_status"] == "UNVERIFIED_CANDIDATE"
    assert records[0]["provenance"]["unit_validation"] == {
        "status": "HOLD",
        "expected_unit": "V",
        "observed_unit": "mV",
    }
    assert records[1]["verification_status"] == "VERIFIED_FROM_SOURCE"


def test_combined_battery_and_bms_limits_use_the_strictest_verified_value():
    merged = _combine_limit_attributes(
        [
            {
                "name": "depth_of_discharge_max_pct",
                "value": 90,
                "unit": "%",
                "verification_status": "VERIFIED_FROM_SOURCE",
            }
        ],
        [
            {
                "name": "depth_of_discharge_max_pct",
                "value": 80,
                "unit": "%",
                "verification_status": "VERIFIED_EXPERIMENTALLY",
            }
        ],
        ("depth_of_discharge_max_pct",),
    )
    limit = next(item for item in merged if item["name"] == "depth_of_discharge_max_pct")
    assert limit["value"] == 80
    assert len(limit["provenance"]["sources"]) == 2


def test_unverified_bms_candidate_blocks_use_of_verified_battery_limit():
    merged = _combine_limit_attributes(
        [
            {
                "name": "depth_of_discharge_max_pct",
                "value": 90,
                "unit": "%",
                "verification_status": "VERIFIED_FROM_SOURCE",
            }
        ],
        [
            {
                "name": "depth_of_discharge_max_pct",
                "value": 75,
                "unit": "%",
                "verification_status": "UNVERIFIED_CANDIDATE",
            }
        ],
        ("depth_of_discharge_max_pct",),
    )
    limit = next(item for item in merged if item["name"] == "depth_of_discharge_max_pct")
    assert limit["value"] == 75
    assert limit["verification_status"] == "UNVERIFIED_CANDIDATE"



def test_missing_component_identity_blocks_verified_attributes():
    records = _attrs(
        {
            "battery-1": {
                "manufacturer": "",
                "model": "LP-100",
                "attributes": [
                    {
                        "name": "battery_voltage_nominal_v",
                        "value": 12.8,
                        "unit": "V",
                        "verification_status": "VERIFIED_FROM_SOURCE",
                    }
                ],
            }
        },
        "battery-1",
    )
    assert records[0]["verification_status"] == "UNVERIFIED_CANDIDATE"
    assert "fabricante y modelo/MPN exactos" in records[0]["provenance"]["calculation_gate"][0]


def test_condition_dependent_oem_attribute_requires_published_operating_condition():
    records = _attrs(
        {
            "battery-1": {
                "manufacturer": "Example OEM",
                "model": "Example Battery 100Ah",
                "attributes": [
                    {
                        "name": "capacity_ah",
                        "value": 100,
                        "unit": "Ah",
                        "verification_status": "VERIFIED_FROM_SOURCE",
                        "condition": "",
                    },
                    {
                        "name": "battery_voltage_nominal_v",
                        "value": 12.8,
                        "unit": "V",
                        "verification_status": "VERIFIED_FROM_SOURCE",
                    },
                ],
            }
        },
        "battery-1",
    )
    assert records[0]["verification_status"] == "UNVERIFIED_CANDIDATE"
    assert records[1]["verification_status"] == "VERIFIED_FROM_SOURCE"
