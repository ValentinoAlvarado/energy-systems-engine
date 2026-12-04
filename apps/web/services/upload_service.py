import hashlib
from pathlib import Path

from energy_engine.datasheet_parser.pipeline import DatasheetIngestionPipeline

MAX_BYTES = 50 * 1024 * 1024


def save_and_extract(uploaded_file, storage_dir: Path) -> dict:
    """Store by content hash and extract while preserving the uploaded filename."""
    original_name = Path(uploaded_file.name).name
    suffix = Path(original_name).suffix.lower()
    if suffix != ".pdf":
        raise ValueError("Solo se admiten archivos PDF en esta versión")
    content = uploaded_file.getvalue()
    if not content:
        raise ValueError("El archivo está vacío")
    if len(content) > MAX_BYTES:
        raise ValueError("El archivo supera el límite de 50 MB")

    source_sha256 = hashlib.sha256(content).hexdigest()
    storage_dir.mkdir(parents=True, exist_ok=True)
    stored_path = storage_dir / f"{source_sha256}{suffix}"
    if not stored_path.exists():
        stored_path.write_bytes(content)

    result = DatasheetIngestionPipeline().ingest_pdf(
        stored_path,
        source_name=original_name,
    )
    result["original_name"] = original_name
    result["stored_name"] = stored_path.name
    result["source_sha256"] = source_sha256
    return result
