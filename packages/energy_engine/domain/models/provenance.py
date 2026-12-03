from pydantic import BaseModel, ConfigDict

class Provenance(BaseModel):
    """Traceable origin of an extracted or measured parameter."""
    model_config = ConfigDict(extra="forbid")
    source_file: str
    page_number: int | None = None
    section: str | None = None
    table_name: str | None = None
    extraction_method: str
    parser_version: str | None = None
    source_revision: str | None = None
    confidence: float | None = None