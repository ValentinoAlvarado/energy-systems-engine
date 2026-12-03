from pydantic import BaseModel, ConfigDict

class SystemRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requirement_id: str
    variable: str
    minimum: float | None = None
    maximum: float | None = None
    unit: str | None = None
    mandatory: bool = True
    evidence_required: bool = True