import pytest
from pydantic import ValidationError

from energy_engine.domain.models.connectivity import ConnectivityProfile


def test_verified_native_modbus_profile_is_native_and_evidenced():
    profile = ConnectivityProfile(
        profile_id="conn-1",
        interface_name="RS-485",
        implementation_status="INTEGRATED",
        physical_layer="RS-485 two-wire",
        protocol="Modbus RTU",
        communication_role="SLAVE_SERVER",
        capabilities=["telemetry_read", "alarms"],
        telemetry_points=["voltage", "current", "active_power"],
        baud_rate=9600,
        verification_status="VERIFIED_FROM_SOURCE",
        source_reference="Manufacturer manual",
        source_revision="Rev. B",
        source_location="Section 7.2, page 34",
        evidence_text="Communication interface: RS-485 / Modbus RTU.",
    )

    assert profile.is_verified_native is True
    assert profile.protocol == "Modbus RTU"
    assert "active_power" in profile.telemetry_points


def test_native_claim_without_oem_evidence_is_not_verified():
    profile = ConnectivityProfile(
        profile_id="conn-2",
        interface_name="Ethernet",
        implementation_status="INTEGRATED",
        protocol="Modbus TCP",
        verification_status="USER_DECLARED",
    )

    assert profile.is_verified_native is False


def test_optional_communication_card_requires_exact_part_number():
    with pytest.raises(ValidationError):
        ConnectivityProfile(
            profile_id="conn-3",
            interface_name="Wi-Fi",
            implementation_status="OPTIONAL_MODULE",
            protocol="MQTT",
        )


def test_source_verified_connectivity_requires_location_and_evidence():
    with pytest.raises(ValidationError):
        ConnectivityProfile(
            profile_id="conn-4",
            interface_name="CAN",
            implementation_status="INTEGRATED",
            protocol="CANopen",
            verification_status="VERIFIED_FROM_SOURCE",
            source_reference="Manual",
        )


def test_baud_rate_must_be_positive():
    with pytest.raises(ValidationError):
        ConnectivityProfile(
            profile_id="conn-5",
            interface_name="RS-485",
            implementation_status="INTEGRATED",
            baud_rate=0,
        )


def test_integrated_protocol_without_telemetry_is_not_verified_native():
    profile = ConnectivityProfile(
        profile_id="conn-no-telemetry",
        interface_name="Ethernet",
        implementation_status="INTEGRATED",
        physical_layer="Ethernet",
        protocol="Modbus TCP",
        verification_status="VERIFIED_FROM_SOURCE",
        source_reference="OEM manual",
        source_revision="Rev. A",
        source_location="Section 2.3, page 7",
        evidence_text="Integrated Ethernet interface.",
    )
    assert profile.is_verified_native is False
