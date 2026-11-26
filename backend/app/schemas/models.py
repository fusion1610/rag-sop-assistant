from pydantic import BaseModel, Field

class Citation(BaseModel):
    """Source reference for a retrieved policy or SOP chunk."""

    chunk_id: str
    source_file: str
    section: str
    grounded: bool

class QueryRequest(BaseModel):
    """Incoming payload for querying SOP and policy documents."""

    user_question: str = Field(..., min_length=2)
    top_k: int = Field(default=5, ge=1, le=50)
    source_file: str | None = None

class QueryResponse(BaseModel):
    """Response returned after retrieval and answer generation."""

    answer: str
    citations: list[Citation]
    is_grounded: bool
    model: str | None = None