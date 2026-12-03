from pydantic import BaseModel, ConfigDict, Field


class Provenance(BaseModel):
    """Traceable origin of an extracted or measured parameter."""

    model_config = ConfigDict(extra="forbid")

    source_file: str
    page_number: int | None = None
    section: str | None = None
    table_name: str | None = None
    table_number: int | None = Field(default=None, ge=1)
    row_index: int | None = Field(default=None, ge=1)
    column_index: int | None = Field(default=None, ge=1)
    column_header: str | None = None
    row_label: str | None = None
    cell_reference: str | None = None
    extraction_method: str
    parser_version: str | None = None
    source_revision: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
