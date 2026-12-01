import hashlib
import io
import re
from typing import Any

from docx import Document as DocxDocument
from pypdf import PdfReader

from app.db.vector_store import vector_store

ALLOWED_FILETYPES = {"pdf", "docx", "txt", "md"}
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50
SECTION_NUMBER_PATTERN = re.compile(r"^\s*#*\s*(\d+(?:\.\d+)*)\b")
HEADING_LINE_PATTERN = re.compile(r"^\s*(?:#{1,6}\s+|\d+(?:\.\d+)*[\).\s]+)")

class IngestService:
    """Parses SOP/policy files into section-aware chunks and upserts them."""

    @staticmethod
    def _to_bytes(file: bytes | bytearray | io.BytesIO | Any) -> bytes:
        """Normalize supported file inputs into raw bytes."""

        if isinstance(file, bytes):
            return file
        if isinstance(file, bytearray):
            return bytes(file)
        if hasattr(file, "read"):
            data = file.read()
            if isinstance(data, str):
                return data.encode("utf-8")
            if isinstance(data, (bytes, bytearray)):
                return bytes(data)
        raise TypeError("Unsupported file input; expected bytes or a readable file-like object.")

    @staticmethod
    def _extract_text(raw_bytes: bytes, filetype: str) -> str:
        """Extract text from pdf, docx, txt, or md bytes."""

        normalized_type = filetype.lower().lstrip(".")
        if normalized_type not in ALLOWED_FILETYPES:
            raise ValueError(
                f"Unsupported filetype '{filetype}'. Allowed types: {', '.join(sorted(ALLOWED_FILETYPES))}."
            )

        if normalized_type in {"txt", "md"}:
            return raw_bytes.decode("utf-8", errors="replace")

        if normalized_type == "docx":
            doc = DocxDocument(io.BytesIO(raw_bytes))
            paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            return "\n\n".join(paragraphs)

        # PDF
        reader = PdfReader(io.BytesIO(raw_bytes))
        pages: list[str] = []
        for page in reader.pages:
            page_text = page.extract_text() or ""
            if page_text.strip():
                pages.append(page_text.strip())

        return "\n\n".join(pages)

    @staticmethod
    def _extract_section_key(heading_line: str) -> str:
        """Extract clean section number (e.g., '3.1') or fall back to 'general'."""

        match = SECTION_NUMBER_PATTERN.match(heading_line)
        if match:
            return match.group(1)
        return "general"

    def _split_into_section(self, text: str) -> list[tuple[str, str]]:
        """Split document text into (section_key, section_body) pairs."""

        sections: list[tuple[str, str]] = []
        current_section = "general"
        current_lines: list[str] = []

        for line in text.splitlines():
            stripped = line.strip()
            if stripped and HEADING_LINE_PATTERN.match(stripped):
                body = "\n".join(current_lines).strip()
                if body:
                    sections.append((current_section, body))
                current_section = self._extract_section_key(stripped)
                current_lines = []
            else:
                current_lines.append(line)

        trailing_body = "\n".join(current_lines).strip()
        if trailing_body:
            sections.append((current_section, trailing_body))

        return sections

    @staticmethod
    def _chunk_section_text(
        text: str, 
        chunk_size: int = CHUNK_SIZE, 
        overlap: int = CHUNK_OVERLAP
        ) -> list[str]:
        """Split a section into sub-chunks of up to chunk_size with overlap."""

        cleaned = " ".join(text.split())
        if not cleaned:
            return []

        if len(cleaned) <= chunk_size:
            return [cleaned]

        step = max(1, chunk_size - overlap)
        chunks: list[str] = []
        start = 0
        length = len(cleaned)

        while start < length:
            end = min(start + chunk_size, length)
            if end < length:
                split_at = cleaned.rfind(" ", start + step // 2, end)
                if split_at > start:
                    end = split_at
            chunk = cleaned[start:end].strip()
            if chunk:
                chunks.append(chunk)
            if end >= length:
                break

            start = max(start+1, end - overlap)

        return chunks

    def ingest_document(
            self,
            file: bytes | bytearray | io.BytesIO | Any,
            filetype: str,
            source_file_name: str
    ) -> dict[str, Any]:
        """Ingest a pdf, docx, txt, or md document into the vector store."""

        raw_bytes = self._to_bytes(file)
        doc_hash = hashlib.sha256(raw_bytes).hexdigest()
        text = self._extract_text(raw_bytes, filetype)

        ids : list[str] = []
        documents : list[str] = []
        metadatas : list[dict[str, str]] = []
        section_counters: dict[str, int] = {}

        sections = self._split_into_section(text)

        for section_key, section_body in sections:
            sub_chunks = self._chunk_section_text(section_body)
            for chunk_text in sub_chunks:
                chunk_index = section_counters.get(section_key, 0)
                section_counters[section_key] = chunk_index + 1

                chunk_id = f"{source_file_name}_{section_key}_{chunk_index}"
                ids.append(chunk_id)
                documents.append(chunk_text)
                metadatas.append(
                    {
                        "source_file": source_file_name,
                        "section": section_key,
                        "doc_hash": doc_hash
                    }
                )

        if ids:
            vector_store.upsert_chunks(
                ids=ids,
                documents=documents,
                metadatas=metadatas
            )

        return {
            "source_file": source_file_name,
            "doc_hash": doc_hash,
            "chunks_ingested_count": len(ids)
        }

ingest_service = IngestService()