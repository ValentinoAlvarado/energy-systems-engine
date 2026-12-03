from pydantic import BaseModel, ConfigDict, Field
from .attribute import AttributeValue
from .provenance import Provenance

class DatasheetRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    component_id: str
    manufacturer: str | None = None
    model: str | None = None
    category: str
    attributes: dict[str, AttributeValue] = Field(default_factory=dict)
    provenance: dict[str, Provenance] = Field(default_factory=dict)