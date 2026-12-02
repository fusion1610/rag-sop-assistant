from pathlib import Path
from fastapi import APIRouter, File, HTTPException, UploadFile
from app.services.ingest_service import ingest_service

router = APIRouter(tags=["ingestion"])

ALLOWED_FILETYPES = {"pdf", "docx", "txt", "md"}

@router.post("/ingest")
async def ingest_document_endpoint(file: UploadFile = File(...)) -> dict:
    """Validate and ingest an uploaded SOP or policy document."""

    filename = (file.filename or "").strip()
    if not filename:
        raise HTTPException(status_code=400, detail="Uploaded file must have a filename.")

    filetype = Path(filename).suffix.lower().lstrip(".")
    if not filetype:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot determine file extension from filename '{filename}'.",
        )

    if filetype not in ALLOWED_FILETYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '.{filetype}'. Supported types: {sorted(ALLOWED_FILETYPES)}.",
        )

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        return ingest_service.ingest_document(
            file=raw_bytes,
            filetype=filetype,
            source_file_name=filename
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc