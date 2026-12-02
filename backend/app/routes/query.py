from fastapi import APIRouter

from app.schemas.models import QueryRequest, QueryResponse
from app.services.query_service import query_service

router = APIRouter(tags=["query"])

@router.post("/query", response_model=QueryResponse)
def query_documents_endpoint(payload: QueryRequest) -> QueryResponse:
    """Retrieve matching policy chunks and generate a grounded answer."""
    return query_service.generate_answer(payload)