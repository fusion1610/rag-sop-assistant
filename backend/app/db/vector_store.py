from typing import Any

import chromadb
from google import genai

from app.config import settings
from app.schemas.models import Citation

class VectorStore:
    """Manages Gemini embeddings and persistent ChromaDB storage for SOP chunks."""

    def __init__(self) -> None:
        # Initialize persistent ChromaDB client and collection
        self.db_client = chromadb.PersistentClient(path=settings.chroma_db_path)
        self.collection = self.db_client.get_or_create_collection(
            name=settings.collection_name
        )

        # Initialize Gemini client for text embeddings
        self.genai_client = genai.Client(api_key=settings.gemini_api_key)
        self.embedding_model = settings.embedding_model

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate embedding vectors for a list of strings."""

        if not texts:
            return []

        response = self.genai_client.models.embed_content(
            model=self.embedding_model,
            contents=texts
        )

        return [emb.values for emb in response.embeddings if emb.values is not None]

    def upsert_chunks(
            self,
            ids: list[str],
            documents: list[str],
            metadatas: list[dict[str,str]]
    ) -> None:
        """Embed and upsert policy or SOP chunks into ChromaDB."""

        if not ids:
            return

        if not (len(ids) == len(documents) == len(metadatas)):
            raise ValueError("ids, documents, and metadatas must have the same length.")

        embeddings = self.embed_texts(documents)
        self.collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas
        )

    def query(
            self,
            user_question: str,
            top_k: int = 5,
            source_file: str | None=None
    ) -> list[dict[str,str]]:
        """Retrieve matching chunks and build Citation objects."""

        query_embeddings = self.embed_texts([user_question])

        if not query_embeddings:
            return []

        where_filter = {"source_file": source_file} if source_file else None

        results = self.collection.query(
            query_embeddings=query_embeddings,
            n_results=top_k,
            where=where_filter
        )

        ids_list = (results.get("ids") or [[]])[0]
        docs_list = (results.get("documents") or [[]])[0]
        metas_list = (results.get("metadatas") or [[]])[0]

        matches: list[dict[str, Any]] = []

        for chunk_id, doc_text, meta in zip(ids_list, docs_list, metas_list):
            safe_meta = meta or {}
            citation = Citation(
                chunk_id=chunk_id,
                source_file=str(safe_meta.get("source_file", "unknown")),
                section=str(safe_meta.get("section", "general")),
                grounded=False
            )

            matches.append(
                {
                    "text": doc_text or "",
                    "citation": citation,
                    "metadata": safe_meta
                }
            )

        return matches

    def get_chunk_by_id(self, chunk_id) -> str | None:
        """Fetch a single chunk's text by ID, returning None if not found."""
        result = self.collection.get(ids=[chunk_id], include=["documents"])
        if not isinstance(result, dict):
            return None

        ids = result.get("ids") or []
        documents = result.get("documents") or []

        if not ids or not documents or documents[0] is None:
            return None

        return str(documents[0])

vector_store = VectorStore()