import json
from typing import Any

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.config import settings
from app.db.vector_store import vector_store
from app.schemas.models import Citation, QueryRequest, QueryResponse

class AnswerPayload(BaseModel):
    """Structured JSON output expected from the generation model."""

    answer: str
    cited_chunk_ids: list[str]

class QueryService:
    """Retrieves SOP chunks, generates grounded answers, and tracks citations."""

    def __init__(self) -> None:
        self.genai_client = genai.Client(api_key=settings.gemini_api_key)
        self.generation_model = settings.generation_model

    @staticmethod
    def _build_context(matches: list[dict[str, Any]]) -> str:
        """Format retrieved chunks with explicit IDs and metadata."""

        blocks: list[str] = []

        for item in matches:
            citation : Citation = item["citation"]
            text: str = item.get("text", "")
            blocks.append(
                f"[Chunk ID: {citation.chunk_id} | File: {citation.source_file} | Section: {citation.section}]\n{text}"
            )

        return "\n\n---\n\n".join(blocks)

    def generate_answer(self, request: QueryRequest) -> QueryResponse:
        """Run retrieval, generate a JSON-structured answer, and mark grounded citations."""

        matches = vector_store.query(
            user_question=request.user_question,
            top_k=request.top_k,
            source_file=request.source_file
        )

        if not matches:
            return QueryResponse(
                answer="No relevant policy or SOP sections were found to answer this question.",
                citations=[],
                is_grounded=False,
                model=self.generation_model,
            )

        context_block = self._build_context(matches)

        system_instruction = (
            "Answer the user's question strictly using the provided SOP/policy chunks. "
            "Only include chunk_id values in cited_chunk_ids that directly support your answer. "
            'Return strictly JSON matching {"answer": str, "cited_chunk_ids": list[str]}.'
        )
        user_content = (
            f"Context Chunks:\n{context_block}\n\n"
            f"Question: {request.user_question}"
        )

        try:
            response = self.genai_client.models.generate_content(
                model = self.generation_model,
                contents = user_content,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    response_schema=AnswerPayload,
                    temperature=0.1
                )
            )

            raw_text = response.text or "{}"
            payload = AnswerPayload.model_validate_json(raw_text)

        except (json.JSONDecodeError, ValueError, Exception):
            payload = AnswerPayload(
                answer="Unable to generate a structured, grounded response at this time.",
                cited_chunk_ids=[],
            )

        cited_set = set(payload.cited_chunk_ids)
        citations: list[Citation] = []
        for item in matches:
            base_citation: Citation = item["citation"]
            citations.append(
                Citation(
                    chunk_id=base_citation.chunk_id,
                    source_file=base_citation.source_file,
                    section=base_citation.section,
                    grounded=base_citation.chunk_id in cited_set,
                )
            )

        is_grounded = any(c.grounded for c in citations)

        return QueryResponse(
            answer=payload.answer,
            citations=citations,
            is_grounded=is_grounded,
            model=self.generation_model,
        )

query_service = QueryService()