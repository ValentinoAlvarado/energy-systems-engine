from fastapi import APIRouter, UploadFile, File, HTTPException
from apps.api.services.document_service import inspect_pdf
router = APIRouter(prefix="/datasheets", tags=["datasheets"])

@router.post("/inspect")
async def inspect_datasheet(file: UploadFile = File(...)):
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=415, detail="Only PDF is supported")
    content = await file.read()
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds 50 MB")
    try:
        return inspect_pdf(content, file.filename or "datasheet.pdf")
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc