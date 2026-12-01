import json
from types import SimpleNamespace
from typing import Any

import pytest

from app.schemas.models import Citation, QueryRequest
from app.services import query_service as qs_module
from app.services.query_service import QueryService


def _make_match(
    chunk_id: str,
    text: str,
    source_file: str = "sop.md",
    section: str = "1.0",
    grounded: bool = False,
) -> dict[str, Any]:
    return {
        "text": text,
        "citation": Citation(
            chunk_id=chunk_id,
            source_file=source_file,
            section=section,
            grounded=grounded,
        ),
        "metadata": {
            "source_file": source_file,
            "section": section,
            "doc_hash": "abc123",
        },
    }


def test_build_context_formats_chunks_and_metadata() -> None:
    matches = [
        _make_match("sop.md_1.0_0", "Reset password every 90 days.", "sop.md", "1.0"),
        _make_match("sop.md_2.1_0", "Escalate P1 incidents within 15m.", "sop.md", "2.1"),
    ]

    context = QueryService._build_context(matches)

    assert "[Chunk ID: sop.md_1.0_0 | File: sop.md | Section: 1.0]" in context
    assert "Reset password every 90 days." in context
    assert "[Chunk ID: sop.md_2.1_0 | File: sop.md | Section: 2.1]" in context
    assert "Escalate P1 incidents within 15m." in context
    assert "\n\n---\n\n" in context


def test_generate_answer_no_matches_skips_model_and_returns_ungrounded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_query(
        user_question: str,
        top_k: int = 5,
        source_file: str | None = None,
    ) -> list[dict[str, Any]]:
        return []

    called_generate = False

    def fake_generate_content(**kwargs: Any) -> Any:
        nonlocal called_generate
        called_generate = True
        raise AssertionError("generate_content should not be called when no matches exist")

    monkeypatch.setattr(qs_module.vector_store, "query", fake_query)
    service = QueryService()
    monkeypatch.setattr(
        service.genai_client.models,
        "generate_content",
        fake_generate_content,
    )

    request = QueryRequest(user_question="What is the leave policy?", top_k=3)
    response = service.generate_answer(request)

    assert called_generate is False
    assert response.citations == []
    assert response.is_grounded is False
    assert response.model == service.generation_model
    assert "No relevant policy or SOP sections" in response.answer


def test_generate_answer_marks_only_cited_chunks_as_grounded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_query_args: dict[str, Any] = {}

    def fake_query(
        user_question: str,
        top_k: int = 5,
        source_file: str | None = None,
    ) -> list[dict[str, Any]]:
        captured_query_args.update(
            {
                "user_question": user_question,
                "top_k": top_k,
                "source_file": source_file,
            }
        )
        return [
            _make_match("sec.md_1.0_0", "MFA is mandatory for VPN access.", "sec.md", "1.0"),
            _make_match("sec.md_3.0_0", "VPN servers reboot Sundays at 02:00 UTC.", "sec.md", "3.0"),
        ]

    def fake_generate_content(**kwargs: Any) -> Any:
        assert "MFA is mandatory for VPN access." in kwargs["contents"]
        assert kwargs["config"].response_mime_type == "application/json"
        return SimpleNamespace(
            text=json.dumps(
                {
                    "answer": "VPN access requires multi-factor authentication.",
                    "cited_chunk_ids": ["sec.md_1.0_0"],
                }
            )
        )

    monkeypatch.setattr(qs_module.vector_store, "query", fake_query)
    service = QueryService()
    monkeypatch.setattr(
        service.genai_client.models,
        "generate_content",
        fake_generate_content,
    )

    request = QueryRequest(
        user_question="How do I access the VPN?",
        top_k=4,
        source_file="sec.md",
    )
    response = service.generate_answer(request)

    assert captured_query_args == {
        "user_question": "How do I access the VPN?",
        "top_k": 4,
        "source_file": "sec.md",
    }
    assert response.answer == "VPN access requires multi-factor authentication."
    assert response.is_grounded is True
    assert [(c.chunk_id, c.grounded) for c in response.citations] == [
        ("sec.md_1.0_0", True),
        ("sec.md_3.0_0", False),
    ]


def test_generate_answer_falls_back_on_malformed_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        qs_module.vector_store,
        "query",
        lambda user_question, top_k=5, source_file=None: [
            _make_match("ops.md_1.0_0", "On-call rotation updates weekly.", "ops.md", "1.0")
        ],
    )

    service = QueryService()
    monkeypatch.setattr(
        service.genai_client.models,
        "generate_content",
        lambda **kwargs: SimpleNamespace(text="not-valid-json"),
    )

    request = QueryRequest(user_question="Who is on call?")
    response = service.generate_answer(request)

    assert response.answer == "Unable to generate a structured, grounded response at this time."
    assert response.is_grounded is False
    assert len(response.citations) == 1
    assert response.citations[0].chunk_id == "ops.md_1.0_0"
    assert response.citations[0].grounded is False