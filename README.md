# 🚀 SOP Knowledge Assistant

> A full-stack Retrieval-Augmented Generation (RAG) assistant that ingests Standard Operating Procedures (SOPs) and internal policy files, answers questions with verified chunk-level citations, and serves full source passages on demand.

<p align="center">
  <!-- Add project banner or screenshot here -->
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.14+-blue">
  <img src="https://img.shields.io/badge/FastAPI-Backend-green">
  <img src="https://img.shields.io/badge/Streamlit-Frontend-ff4b4b">
  <img src="https://img.shields.io/badge/Deployed-Render-46E3B7">
  <img src="https://img.shields.io/badge/Status-Active-success">
  <img src="https://img.shields.io/badge/License-MIT-yellow">
</p>

## 🌐 Live Demo

- **Application (Live on Render):** [https://rag-sop-assistant.onrender.com](https://rag-sop-assistant.onrender.com)
- **Local API Documentation (Swagger UI):** [http://localhost:8000/docs](http://localhost:8000/docs)
- **GitHub Repository:** [https://github.com/fusion1610/rag-sop-assistant](https://github.com/fusion1610/rag-sop-assistant)

---

## 📌 Overview

SOP Knowledge Assistant is a retrieval-augmented question-answering application built for teams that rely on written Standard Operating Procedures, incident runbooks, and compliance policies. Users upload `.pdf`, `.docx`, `.txt`, or `.md` documents into a FastAPI backend, which splits the text along numbered sections into overlapping chunks, embeds them with Google Gemini, and stores them in ChromaDB.

When a user asks a question from the Streamlit interface, the backend retrieves top matching chunks—optionally filtered by source document—and prompts Gemini to return a structured JSON payload containing both the answer and the exact `chunk_id` values that support it. Each citation card displays whether that chunk grounded the answer and fetches the full underlying chunk text lazily via `GET /chunks/{chunk_id}`.

Engineering leads, operations teams, and new hires benefit from fast, traceable answers without digging through multi-page PDFs or guessing whether a response came from policy text or model priors. What makes this implementation practical is the strict link between structured `cited_chunk_ids`, explicit `grounded` flags, safe `404` handling on missing chunk lookups, and session-state caching in the UI.

## 🎯 Problem Statement

Operational SOPs and policy documents often span dozens of pages across separate files and versions. During high-pressure events—such as production incidents, escalations, or audits—teams need exact rules, SLAs, and steps rather than vague summaries.

Traditional keyword search misses relevant phrasing or returns disconnected paragraphs without context, while ungrounded LLM chat can invent steps or blend policies from unrelated documents. Without verified chunk citations and direct passage inspection, users cannot quickly confirm whether an answer actually reflects the approved SOP.

SOP Knowledge Assistant solves this by combining section-aware chunking, source filtering, structured citation tracking, on-demand chunk retrieval, and single-container deployment on Render.

## ✨ Key Features

- **Multi-Format SOP Ingestion:** Parses `.pdf`, `.docx`, `.txt`, and `.md` uploads through `POST /ingest` and upserts embeddings into persistent ChromaDB storage.
- **Section-Aware Overlapping Chunking:** Splits documents by numbered headings into 500-character chunks with 50-character overlap and deterministic IDs (`<filename>_<section>_<index>`).
- **Structured Grounding & Citation Flags:** Uses Pydantic structured output (`answer` and `cited_chunk_ids`) so `grounded` is set to `true` only for chunks explicitly cited in the generated response.
- **Lazy Single-Chunk Lookup & Session Caching:** Queries `GET /chunks/{chunk_id}` when a user expands a citation card, returns HTTP `404` when a chunk does not exist, and caches valid texts in `st.session_state.chunk_cache`.
- **Source Filtering & Single-Container Deployment:** Supports filtering queries and citations by source file and packages FastAPI and Streamlit into a single Docker image orchestrated by `start.sh` on Render.

## 🏗️ System Architecture

The system runs FastAPI and Streamlit inside a single Docker container, coordinated via `start.sh`. Streamlit serves the user interface on the external `$PORT` while communicating internally with FastAPI over `http://127.0.0.1:8000` for document ingestion, vector search, and Gemini generation.

<p align="center">
  <img src="docs/architecture.png"
       alt="System Architecture"
       width="850">
</p>

### Architecture Components

1. **Frontend:** Streamlit app (`ui/app.py`) handling file uploads, health checks, question submission, source filtering, citation cards, and `st.session_state.chunk_cache`.
2. **Backend:** FastAPI service running internally on port `8000`, exposing `/health`, `/ingest`, `/query`, and `/chunks/{chunk_id}` with request/response validation via Pydantic models.
3. **Process Orchestration:** Root `Dockerfile` and `start.sh` launch Uvicorn in the background, wait for `/health` readiness, and serve Streamlit on Render's dynamic `$PORT`.
4. **AI/ML Layer:** Google Gemini embeddings and structured JSON generation (`google-genai`) paired with section-aware chunking and citation grounding verification.
5. **Database:** Persistent ChromaDB collection storing chunk embeddings, document text, and metadata (`source_file`, `section`).
6. **External Services:** Google Gemini API (`GEMINI_API_KEY`) for text embeddings and answer generation.

## 🛠️ Tech Stack

| Category | Technologies |
|---|---|
| Language | Python 3.14+ |
| Backend | FastAPI, Uvicorn, Pydantic |
| Frontend | Streamlit, Requests |
| Database | ChromaDB (PersistentClient) |
| AI/ML | Google GenAI SDK, Gemini Embeddings, Document Parsers (`pypdf`, `python-docx`) |
| LLM | Google Gemini (`gemini-3.5-flash-lite` / configured `GENERATION_MODEL`) |
| Deployment | Docker (Single-Container), Render |
| Tools | Git, GitHub, pytest |

## ⚙️ How It Works

1. User uploads an SOP file (`.pdf`, `.docx`, `.txt`, or `.md`) in the Streamlit sidebar or sends a question in the query bar.
2. Streamlit forwards the request over `API_BASE_URL` (`http://127.0.0.1:8000` inside the container) to FastAPI, which validates the file type or JSON payload (`QueryRequest`).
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
│   └── requirements.txt
│
├── ui/
│   └── app.py
│
├── tests/
├── docs/
├── Dockerfile
├── start.sh
├── .dockerignore
├── .env.example
└── README.md
```

## 🚀 Getting Started

### Prerequisites

- Python 3.14+
- Git
- Docker (optional, for single-container local run)
- Google Gemini API key (`GEMINI_API_KEY`)

### 1. Clone the repository

```bash
git clone https://github.com/fusion1610/rag-sop-assistant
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

```bash
pip install -r backend/requirements.txt
```

### 4. Configure environment variables

Create a `.env` file inside `backend/` (or pass variables directly when running Docker):

```env
GEMINI_API_KEY=your_gemini_api_key_here
GENERATION_MODEL=gemini-3.5-flash-lite
EMBEDDING_MODEL=gemini-embedding-001
CHROMA_DB_PATH=./chroma_db
COLLECTION_NAME=sop_policies
```

Never commit actual credentials.

### 5. Run the application

**Option A — Local Python terminals:**

Start the FastAPI backend:

```bash
uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal, start the Streamlit frontend:

```bash
API_BASE_URL=[http://127.0.0.1:8000](http://127.0.0.1:8000) streamlit run ui/app.py
```

**Option B — Single Docker container (same setup used on Render):**

```bash
docker build -t rag-sop-assistant .
docker run -d --name rag-sop-assistant \
  -p 8501:8501 \
  --env-file backend/.env \
  -v chroma_data:/app/chroma_db \
  rag-sop-assistant
```

Application (Streamlit):
http://localhost:8501

Live Deployment (Render):
https://rag-sop-assistant.onrender.com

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

- LinkedIn: https://www.linkedin.com/in/yash-verma-5a84641a9/
- GitHub: https://github.com/fusion1610
- Email: vermayash.16@gmail.com

---

⭐ If you find this project useful, consider giving it a star!