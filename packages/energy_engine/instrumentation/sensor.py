from pydantic import BaseModel

class SensorSpec(BaseModel):
    sensor_id: str
    measured_variable: str
    minimum: float | None = None
    maximum: float | None = None
    accuracy: float | None = None
    sample_rate_hz: float | None = None