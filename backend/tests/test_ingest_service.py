import hashlib
import io
from typing import Any

import pytest

from app.services import ingest_service as is_module
from app.services.ingest_service import IngestService

@pytest.fixture
def service_and_upserts(monkeypatch: pytest.MonkeyPatch) -> tuple[Any, list[dict[str, Any]]]:
    calls: list[dict[str, Any]] = []

    def fake_upsert_chunks(
            ids: list[str],
            documents: list[str],
            metadatas: list[dict[str, str]]
    ) -> None:
        calls.append(
            {
                "ids": ids,
                "documents": documents,
                "metadatas": metadatas
            }
        )

    monkeypatch.setattr(is_module.vector_store, "upsert_chunks", fake_upsert_chunks)
    return IngestService(), calls

def test_to_bytes_and_extract_text_validation() -> None:
    assert IngestService._to_bytes(b"hello") == b"hello"
    assert IngestService._to_bytes(bytearray(b"world")) == b"world"
    assert IngestService._to_bytes(io.BytesIO(b"stream")) == b"stream"
    assert IngestService._extract_text(b"# Title\nBody", "md") == "# Title\nBody"
    assert IngestService._extract_text(b"Plain text", ".txt") == "Plain text"

    with pytest.raises(TypeError):
        IngestService._to_bytes(123456)

    with pytest.raises(ValueError):
        IngestService._extract_text(b"data", "csv")

def test_split_into_section_and_chunk_section_text() -> None:
    svc = IngestService()
    sample = (
        "Intro before headings.\n\n"
        "1.0 Overview\n"
        "First section body.\n\n"
        "2.1 Escalation Rules\n"
        "Second section body."
    )

    sections = svc._split_into_section(sample)
    assert sections == [
        ("general", "Intro before headings."),
        ("1.0", "First section body."),
        ("2.1", "Second section body."),
    ]
    assert IngestService._chunk_section_text("   hello   world   ") == ["hello world"]
    assert IngestService._chunk_section_text("   \n\t  ") == []

    long_text = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda"
    chunks = IngestService._chunk_section_text(long_text, chunk_size=22, overlap=6)
    assert len(chunks) > 1
    assert all(len(c) <= 22 for c in chunks)

def test_ingest_document_upserts_chunks_and_returns_summary(
    service_and_upserts: tuple[IngestService, list[dict[str, Any]]],
) -> None:
    service, calls = service_and_upserts
    raw = b"1.0 Access Policy\nUsers must rotate keys every 90 days.\n\n2.0 Support\nContact security."
    expected_hash = hashlib.sha256(raw).hexdigest()

    summary = service.ingest_document(
        file=io.BytesIO(raw),
        filetype="md",
        source_file_name="policy.md",
    )

    assert summary == {
        "source_file": "policy.md",
        "doc_hash": expected_hash,
        "chunks_ingested_count": 2,
    }
    assert len(calls) == 1
    assert calls[0]["ids"] == ["policy.md_1.0_0", "policy.md_2.0_0"]
    assert calls[0]["documents"] == [
        "Users must rotate keys every 90 days.",
        "Contact security.",
    ]
    assert calls[0]["metadatas"] == [
        {"source_file": "policy.md", "section": "1.0", "doc_hash": expected_hash},
        {"source_file": "policy.md", "section": "2.0", "doc_hash": expected_hash},
    ]


def test_ingest_empty_document_skips_upsert(
    service_and_upserts: tuple[IngestService, list[dict[str, Any]]],
) -> None:
    service, calls = service_and_upserts

    summary = service.ingest_document(
        file=b"   \n  ",
        filetype="txt",
        source_file_name="empty.txt",
    )

    assert summary["chunks_ingested_count"] == 0
    assert calls == []