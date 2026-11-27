import pytest
from typing import Any
from app.db import vector_store as vs_module

class FakeCollection:
    def __init__(self) -> None:
        self.records: dict[str, tuple[dict, str]] = {}

    def upsert(self, ids: list[str], documents: list[str], metadatas: list[dict], embeddings: list[list[float]] | None = None) -> None:
        for chunk_id, doc, meta in zip(ids, documents, metadatas):
            self.records[chunk_id] = (doc, meta)

    def query(
            self,
            query_embeddings: list[list[float]],
            n_results: int=5,
            where: dict[str, Any] | None = None
    ) -> dict[str, list[list[Any]]]:
        self.last_query = {
            "query_embeddings": query_embeddings,
            "n_results": n_results,
            "where": where,
        }

        matched_ids: list[str] = []
        matched_docs: list[str] = []
        matched_metas: list[dict[str, Any]] = []

        for chunk_id, (doc, meta) in self.records.items():
            if where:
                if any(meta.get(key) != val for key, val in where.items()):
                    continue
            matched_ids.append(chunk_id)
            matched_docs.append(doc)
            matched_metas.append(meta)

            if len(matched_ids) >= n_results:
                break

        return {
            "ids": [matched_ids],
            "documents": [matched_docs],
            "metadatas": [matched_metas],
        }


@pytest.fixture
def isolated_store(monkeypatch: pytest.MonkeyPatch) -> tuple[Any, FakeCollection]:
    fake_col = FakeCollection()
    monkeypatch.setattr(vs_module.vector_store, "collection", fake_col, raising=False)
    monkeypatch.setattr(
        vs_module.vector_store,
        "embed_texts",
        lambda texts: [[0.1, 0.2, 0.3] for _ in texts]
    )

    return vs_module.vector_store, fake_col

def test_upsert_and_overwrite_existing_chunk(isolated_store: tuple[Any, FakeCollection]) -> None:
    store, fake_col = isolated_store
    store.upsert_chunks(
        ids=["doc.md_1.0_0"],
        documents=["Initial policy text"],
        metadatas=[{"source_file": "doc.md", "section": "1.0", "doc_hash": "hash_v1"}]
    )
    assert len(fake_col.records) == 1
    assert fake_col.records["doc.md_1.0_0"] == (
        "Initial policy text",
        {"source_file": "doc.md", "section": "1.0", "doc_hash": "hash_v1"},
    )
    store.upsert_chunks(
        ids=["doc.md_1.0_0"],
        documents=["Updated policy text"],
        metadatas=[{"source_file": "doc.md", "section": "1.0", "doc_hash": "hash_v2"}],
    )
    assert len(fake_col.records) == 1
    assert fake_col.records["doc.md_1.0_0"] == (
        "Updated policy text",
        {"source_file": "doc.md", "section": "1.0", "doc_hash": "hash_v2"},
    )


def test_upsert_length_mismatch_raises(isolated_store: tuple[Any, FakeCollection]) -> None:
    store, fake_col = isolated_store

    with pytest.raises((ValueError, TypeError)):
        store.upsert_chunks(
            ids=["doc.md_1.0_0", "doc.md_1.0_1"],
            documents=["Chunk one", "Chunk two"],
            metadatas=[{"source_file": "doc.md", "section": "1.0", "doc_hash": "hash1"}],
        )

    assert fake_col.records == {}

def test_query_returns_matches_and_citations(isolated_store: tuple[Any, FakeCollection]) -> None:
    store, _ = isolated_store
    store.upsert_chunks(
        ids=["doc.md_2.0_0", "other.md_1.0_0"],
        documents=["Escalation policy", "Onboarding guide"],
        metadatas=[
            {"source_file": "doc.md", "section": "2.0", "doc_hash": "h1"},
            {"source_file": "other.md", "section": "1.0", "doc_hash": "h2"},
        ],
    )

    results = store.query("How do escalations work?", top_k=5, source_file="doc.md")

    assert len(results) == 1
    assert results[0]["text"] == "Escalation policy"
    assert results[0]["metadata"] == {"source_file": "doc.md", "section": "2.0", "doc_hash": "h1"}

    citation = results[0]["citation"]
    assert citation.chunk_id == "doc.md_2.0_0"
    assert citation.source_file == "doc.md"
    assert citation.section == "2.0"
    assert citation.grounded is False

def test_query_empty_or_non_matching_returns_empty_list(
    isolated_store: tuple[Any, FakeCollection],
) -> None:
    store, _ = isolated_store

    assert store.query("Any question") == []

    store.upsert_chunks(
        ids=["doc.md_1.0_0"],
        documents=["Policy content"],
        metadatas=[{"source_file": "doc.md", "section": "1.0", "doc_hash": "h1"}],
    )

    assert store.query("Any question", source_file="nonexistent.md") == []