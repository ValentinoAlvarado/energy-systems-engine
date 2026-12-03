from pydantic import BaseModel

class AcquisitionChannel(BaseModel):
    channel_id: str
    interface: str
    isolation_required: bool = False
    protocol: str | None = None