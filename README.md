# 🚀 SOP Knowledge Assistant

> A full-stack Retrieval-Augmented Generation (RAG) assistant that ingests Standard Operating Procedures (SOPs) and internal policy files, answers questions with verified chunk-level citations, and serves full source passages on demand.

<p align="center">
  <!-- Add project banner or screenshot here -->
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-blue">
  <img src="https://img.shields.io/badge/FastAPI-Backend-green">
  <img src="https://img.shields.io/badge/Streamlit-Frontend-ff4b4b">
  <img src="https://img.shields.io/badge/Status-Active-success">
  <img src="https://img.shields.io/badge/License-MIT-yellow">
</p>

## 🌐 Live Demo

- **Application (Streamlit UI):** [http://localhost:8501](http://localhost:8501)
- **API Documentation (Swagger UI):** [http://localhost:8000/docs](http://localhost:8000/docs)
- **GitHub Repository:** [Source Code](YOUR_GITHUB_URL)

---

## 📌 Overview

SOP Knowledge Assistant is a retrieval-augmented question-answering application built for teams that rely on written Standard Operating Procedures, incident runbooks, and compliance policies. Users upload `.pdf`, `.docx`, `.txt`, or `.md` documents into a FastAPI backend, which splits the text along numbered sections into overlapping chunks, embeds them with Google Gemini, and stores them in ChromaDB.

When a user asks a question from the Streamlit interface, the backend retrieves top matching chunks—optionally filtered by source document—and prompts Gemini to return a structured JSON payload containing both the answer and the exact `chunk_id` values that support it. Each citation card displays whether that chunk grounded the answer and fetches the full underlying chunk text lazily via `GET /chunks/{chunk_id}`.

Engineering leads, operations teams, and new hires benefit from fast, traceable answers without digging through multi-page PDFs or guessing whether a response came from policy text or model priors. What makes this implementation practical is the strict link between structured `cited_chunk_ids`, explicit `grounded` flags, safe `404` handling on missing chunk lookups, and session-state caching in the UI.

## 🎯 Problem Statement

Operational SOPs and policy documents often span dozens of pages across separate files and versions. During high-pressure events—such as production incidents, escalations, or audits—teams need exact rules, SLAs, and steps rather than vague summaries.

Traditional keyword search misses relevant phrasing or returns disconnected paragraphs without context, while ungrounded LLM chat can invent steps or blend policies from unrelated documents. Without verified chunk citations and direct passage inspection, users cannot quickly confirm whether an answer actually reflects the approved SOP.

SOP Knowledge Assistant solves this by combining section-aware chunking, source filtering, structured citation tracking, on-demand chunk retrieval, and containerized deployment.

## ✨ Key Features

- **Multi-Format SOP Ingestion:** Parses `.pdf`, `.docx`, `.txt`, and `.md` uploads through `POST /ingest` and upserts embeddings into persistent ChromaDB storage.
- **Section-Aware Overlapping Chunking:** Splits documents by numbered headings into 500-character chunks with 50-character overlap and deterministic IDs (`<filename>_<section>_<index>`).
- **Structured Grounding & Citation Flags:** Uses Pydantic structured output (`answer` and `cited_chunk_ids`) so `grounded` is set to `true` only for chunks explicitly cited in the generated response.
- **Lazy Single-Chunk Lookup & Session Caching:** Queries `GET /chunks/{chunk_id}` when a user expands a citation card, returns HTTP `404` when a chunk does not exist, and caches valid texts in `st.session_state.chunk_cache`.
- **Source Filtering & Containerized Runtime:** Supports filtering queries and citations by source file and runs `backend` and `ui` together via Docker Compose with a persistent ChromaDB volume.

## 🏗️ System Architecture

The system separates the Streamlit web client from the FastAPI service layer, Gemini embedding/generation models, and persistent ChromaDB vector storage, connected over Docker Compose or local ports.

<p align="center">
  <img src="docs/architecture.png"
       alt="System Architecture"
       width="850">
</p>

### Architecture Components

1. **Frontend:** Streamlit app (`ui/app.py`) handling file uploads, health checks, question submission, source filtering, citation cards, and `st.session_state.chunk_cache`.
2. **Backend:** FastAPI service exposing `/health`, `/ingest`, `/query`, and `/chunks/{chunk_id}` with request/response validation via Pydantic models.
3. **AI/ML Layer:** Google Gemini embeddings and structured JSON generation (`google-genai`) paired with section-aware chunking and citation grounding verification.
4. **Database:** Persistent ChromaDB collection storing chunk embeddings, document text, and metadata (`source_file`, `section`), backed by a Docker volume (`chroma_data`).
5. **External Services:** Google Gemini API (`GEMINI_API_KEY`) for text embeddings and answer generation.

## 🛠️ Tech Stack

| Category | Technologies |
|---|---|
| Language | Python 3.14+ |
| Backend | FastAPI, Uvicorn, Pydantic |
| Frontend | Streamlit, Requests |
| Database | ChromaDB (PersistentClient) |
| AI/ML | Google GenAI SDK, Gemini Embeddings, Document Parsers (`pypdf`, `python-docx`) |
| LLM | Google Gemini (`gemini-3.5-flash-lite` / configured `GENERATION_MODEL`) |
| Deployment | Docker, Docker Compose |
| Tools | Git, GitHub, pytest |

## ⚙️ How It Works

1. User uploads an SOP file (`.pdf`, `.docx`, `.txt`, or `.md`) in the Streamlit sidebar or sends a question in the query bar.
2. Backend validates the HTTP request, file type, or JSON payload (`QueryRequest`).
3. For ingestion, `IngestService` extracts text, splits by numbered sections into overlapping chunks, and computes embeddings.
4. For queries, `VectorStore.query` retrieves top-`k` matching chunks (filtered by `source_file` if set), and `QueryService` prompts Gemini for structured JSON (`answer` + `cited_chunk_ids`).
5. `QueryService` matches `cited_chunk_ids` against retrieved chunk IDs to set each citation's `grounded` flag and computes overall `is_grounded`.
6. Streamlit displays the answer and expandable citation cards, fetching full passage text via `GET /chunks/{chunk_id}` on demand.

## 📂 Project Structure

```text
rag-sop-assistant/
│
├── backend/
│   ├── app/
│   │   ├── db/
│   │   │   └── vector_store.py
│   │   ├── routes/
│   │   │   └── chunks.py
│   │   ├── schemas/
│   │   │   └── models.py
│   │   ├── services/
│   │   │   ├── ingest_service.py
│   │   │   └── query_service.py
│   │   ├── config.py
│   │   └── main.py
│   ├── requirements.txt
│   └── Dockerfile
│
├── ui/
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
│
├── tests/
├── docs/
├── docker-compose.yml
├── .dockerignore
├── .env.example
└── README.md
```

## 🚀 Getting Started

### Prerequisites

- Python 3.11+
- Git
- Docker & Docker Compose (optional, for containerized run)
- Google Gemini API key (`GEMINI_API_KEY`)

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_URL
cd rag-sop-assistant
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it:

Windows:
```bash
.venv\Scripts\activate
```

Linux/macOS:
```bash
source .venv/bin/activate
```

### 3. Install dependencies

Install backend and UI dependencies in your environment (or separately inside `backend/` and `ui/`):

```bash
pip install -r backend/requirements.txt
pip install -r ui/requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root from `.env.example`:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GENERATION_MODEL=gemini-2.5-flash
EMBEDDING_MODEL=text-embedding-004
CHROMA_DB_PATH=./chroma_db
COLLECTION_NAME=sop_chunks
```

Never commit actual credentials.

### 5. Run the application

Start the FastAPI backend:

```bash
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

In a second terminal, start the Streamlit frontend:

```bash
API_BASE_URL=http://localhost:8000 streamlit run ui/app.py
```

Or run both containers with Docker Compose:

```bash
docker compose up --build -d
```

Application (Streamlit):
http://localhost:8501

Backend & API Documentation:
http://localhost:8000
http://localhost:8000/docs

## 📊 Results & Evaluation

| Metric | Result |
|---|---|
| Chunk Lookup Status Contract | `200 OK` (`{chunk_id: text}`) for existing IDs, `404 Not Found` for missing IDs |
| Grounding Precision on Unrelated Queries | `is_grounded = False` when no retrieved chunk supports an answer |
| Chunk Cache Behavior | Valid lookups cached in `st.session_state.chunk_cache`; failed lookups not cached |

Evaluation relies on ingesting sample SOP documents (such as incident response and escalation procedures) and testing factual SLA lookups, escalation rules, security exceptions, single-chunk retrieval by `chunk_id`, and out-of-scope negative questions.

## 🧪 Testing

Run unit and API tests from the repository root with `pytest`:

```bash
pytest
```

Verify key behaviors across ingestion, querying, grounding, and chunk lookup:
- `POST /ingest` chunks uploaded SOP files and stores metadata (`source_file`, `section`).
- `POST /query` returns `answer`, `citations`, and `is_grounded`, matching `cited_chunk_ids` against retrieved chunks.
- `GET /chunks/{chunk_id}` returns `200` for stored chunks and `404` for nonexistent IDs without caching failures in the UI.

## 🔮 Future Improvements

- Add automated integration tests covering `/ingest`, `/query`, `/chunks/{chunk_id}`, and `chunk_cache` behavior in `tests/`.
- Support document listing, re-ingestion deduplication by SHA-256 hash, and document deletion from the UI and API.
- Add hybrid search (keyword/BM25 + dense vector retrieval) and re-ranking for dense multi-page SOPs.

## 👨‍💻 Author

**Yash Verma**

- LinkedIn: YOUR_LINKEDIN_URL
- GitHub: YOUR_GITHUB_URL
- Portfolio: YOUR_PORTFOLIO_URL
- Email: YOUR_EMAIL

---

⭐ If you find this project useful, consider giving it a star!