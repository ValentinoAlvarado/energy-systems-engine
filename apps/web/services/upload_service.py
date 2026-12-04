from pathlib import Path
from uuid import uuid4

from energy_engine.datasheet_parser.pipeline import DatasheetIngestionPipeline

MAX_BYTES = 50 * 1024 * 1024
SUPPORTED_EXTENSIONS = {
    ".pdf", ".docx", ".xlsx", ".csv", ".txt",
    ".png", ".jpg", ".jpeg", ".tif", ".tiff",
}


def save_and_extract(uploaded_file, storage_dir: Path) -> dict:
    original_name = Path(uploaded_file.name).name
    suffix = Path(original_name).suffix.lower()
    content = uploaded_file.getvalue()

    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Formato no admitido: {suffix}")
    if not content:
        raise ValueError("El archivo está vacío")
    if len(content) > MAX_BYTES:
        raise ValueError("El archivo supera el límite de 50 MB")

    storage_dir.mkdir(parents=True, exist_ok=True)
    stored_path = storage_dir / f"{uuid4().hex}{suffix}"
    stored_path.write_bytes(content)

    result = DatasheetIngestionPipeline().ingest_file(
        stored_path,
        source_name=original_name,
    )
    result["original_name"] = original_name
    result["stored_name"] = stored_path.name
    result["stored_path"] = str(stored_path)
    return result
