from __future__ import annotations
from pydantic import BaseModel, ConfigDict, Field

class AttributeValue(BaseModel):
    """A parameter value with explicit SI unit and verification state."""
    model_config = ConfigDict(extra="forbid")
    canonical_name: str
    value: float | str | bool | None
    unit: str | None = None
    original_value: str | None = None
    uncertainty: float | None = Field(default=None, ge=0)
    verification_status: str = "UNVERIFIED"