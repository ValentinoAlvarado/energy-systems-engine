from energy_engine.domain.models.component import Component
from energy_engine.domain.models.connectivity import ConnectivityProfile


def test_component_owns_typed_commercial_connectivity_profiles():
    profile = ConnectivityProfile(
        profile_id="conn-1",
        interface_name="Ethernet",
        implementation_status="INTEGRATED",
        physical_layer="Ethernet 100BASE-TX",
        protocol="Modbus TCP",
        capabilities=["telemetry_read"],
        telemetry_points=["active_power"],
        verification_status="VERIFIED_FROM_SOURCE",
        source_reference="OEM communication manual",
        source_revision="Rev. 3",
        source_location="Section 4.1, page 12",
        evidence_text="The inverter provides an integrated Ethernet port.",
    )
    component = Component(
        component_id="INV-001",
        category="inverter",
        manufacturer="Example OEM",
        model="INV-X",
        connectivity_profiles=[profile],
    )

    assert len(component.connectivity_profiles) == 1
    assert component.connectivity_profiles[0].is_verified_native
