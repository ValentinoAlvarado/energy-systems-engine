import pytest
from pydantic import ValidationError

from energy_engine.domain.models.port import Port


def test_port_accepts_user_defined_medium_and_attributes():
    port = Port(
        port_id="p-1",
        name="Hydrogen outlet",
        medium="hydrogen_gas",
        signal_type="H2",
        direction="output",
        attributes={"pressure_max_bar": 30, "purity_pct": 99.99},
    )
    assert port.medium == "hydrogen_gas"
    assert port.attributes["pressure_max_bar"] == 30
    assert port.verification_status == "UNVERIFIED"


def test_port_rejects_inverted_voltage_range():
    with pytest.raises(ValidationError):
        Port(
            port_id="p-1",
            name="invalid",
            medium="dc_power",
            voltage_min_v=48,
            voltage_max_v=12,
        )


def test_port_verification_requires_valid_status_vocabulary():
    with pytest.raises(ValidationError):
        Port(
            port_id="p-1",
            name="port",
            medium="dc_power",
            verification_status="PASSED",
        )
