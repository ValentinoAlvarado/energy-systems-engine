from pydantic import BaseModel, ConfigDict, Field
from .attribute import AttributeValue
from .connectivity import ConnectivityProfile

class Component(BaseModel):
    """Manufacturer-independent component representation."""
    model_config = ConfigDict(extra="forbid")
    component_id: str
    category: str
    manufacturer: str | None = None
    model: str | None = None
    attributes: dict[str, AttributeValue] = Field(default_factory=dict)
    ports: list[dict] = Field(default_factory=list)
    connectivity_profiles: list[ConnectivityProfile] = Field(default_factory=list)