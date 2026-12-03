from pydantic import BaseModel, Field

class SimulationScenario(BaseModel):
    scenario_id: str
    duration_s: float = Field(gt=0)
    inputs: dict[str, float]