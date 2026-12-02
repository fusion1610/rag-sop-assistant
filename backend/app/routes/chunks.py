from fastapi import APIRouter, HTTPException

from app.db.vector_store import vector_store

router = APIRouter()

@router.get("/chunks/{chunk_id}")
def get_chunk(chunk_id: str) -> dict[str, str]:
    """Retrieve a single chunk's text by chunk_id."""
    chunk_text = vector_store.get_chunk_by_id(chunk_id)
    if chunk_text is None:
        raise HTTPException(
            status_code=404,
            detail=f"Chunk {chunk_id} not found"
        )
    return {chunk_id: chunk_text}