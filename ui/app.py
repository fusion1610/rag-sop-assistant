import os
import requests
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "[http://127.0.0.1:8000](http://127.0.0.1:8000)").rstrip("/")

st.set_page_config(
    page_title="SOP Knowledge Assistant",
    page_icon="📄",
    layout="wide",
)


def init_session_state() -> None:
    """Safely initialize session state keys across Streamlit reruns."""
    if "query_result" not in st.session_state:
        st.session_state.query_result = None
    if "source_filter" not in st.session_state:
        st.session_state.source_filter = "ALL"
    if "ingest_status" not in st.session_state:
        st.session_state.ingest_status = None
    if "chunk_cache" not in st.session_state:
        st.session_state.chunk_cache = {}
    if "ingested_sources" not in st.session_state:
        st.session_state.ingested_sources = []


def get_health_status() -> bool:
    """Check whether the FastAPI backend is reachable."""
    try:
        resp = requests.get(f"{API_BASE_URL}/health", timeout=3)
        return resp.ok
    except requests.RequestException:
        return False


def ingest_file(uploaded_file) -> tuple[bool, str]:
    """Send an uploaded file to FastAPI's /ingest endpoint."""
    files = {
        "file": (
            uploaded_file.name,
            uploaded_file.getvalue(),
            uploaded_file.type or "application/octet-stream",
        )
    }

    try:
        resp = requests.post(f"{API_BASE_URL}/ingest", files=files, timeout=60)
        data = resp.json() if resp.content else {}
        if resp.ok:
            chunks = data.get("chunks_ingested_count")
            if chunks is None:
                chunks = data.get("chunks_ingested")
            extra = f" ({chunks} chunks)" if chunks is not None else ""
            if uploaded_file.name not in st.session_state.ingested_sources:
                st.session_state.ingested_sources.append(uploaded_file.name)
            return True, f"Ingested '{uploaded_file.name}'{extra}."
        detail = data.get("detail", f"HTTP {resp.status_code}")
        return False, f"Ingestion failed: {detail}"
    except requests.RequestException as exc:
        return False, f"Could not reach /ingest endpoint: {exc}"


def run_query(user_question: str, top_k: int, source_file: str | None) -> tuple[bool, dict | str]:
    """Send a question to FastAPI's /query endpoint."""
    payload = {
        "user_question": user_question,
        "top_k": top_k,
        "source_file": source_file or None,
    }

    try:
        resp = requests.post(f"{API_BASE_URL}/query", json=payload, timeout=60)
        data = resp.json() if resp.content else None
        if resp.ok and isinstance(data, dict):
            return True, data
        detail = data.get("detail", f"HTTP {resp.status_code}") if isinstance(data, dict) else f"HTTP {resp.status_code}"
        return False, f"Query failed: {detail}"
    except requests.RequestException as exc:
        return False, f"Could not reach /query endpoint: {exc}"


def fetch_chunk_text(chunk_id: str) -> str | None:
    """Fetch chunk text from GET /chunks/{chunk_id} and cache valid results."""
    cache: dict[str, str] = st.session_state.chunk_cache
    if chunk_id in cache:
        return cache[chunk_id]

    try:
        resp = requests.get(f"{API_BASE_URL}/chunks/{chunk_id}", timeout=10)
        if not resp.ok:
            return None
        data = resp.json() if resp.content else {}
        if isinstance(data, dict) and chunk_id in data and isinstance(data[chunk_id], str):
            cache[chunk_id] = data[chunk_id]
            return data[chunk_id]
        return None
    except requests.RequestException:
        return None


def render_sidebar() -> None:
    """Render backend status and document ingestion controls in the sidebar."""
    with st.sidebar:
        st.header("Backend & Ingestion 📥")
        if get_health_status():
            st.success(f"API Online ({API_BASE_URL})")
        else:
            st.error(f"API Offline ({API_BASE_URL})")

        st.divider()

        uploaded_file = st.file_uploader(
            "Upload SOP Document",
            type=["pdf", "docx", "txt", "md"],
        )

        if st.button("Upload & Ingest", type="primary", use_container_width=True):
            if uploaded_file is None:
                st.session_state.ingest_status = ("error", "Please choose a file first")
            else:
                with st.spinner("Ingesting document..."):
                    ok, msg = ingest_file(uploaded_file)
                st.session_state.ingest_status = ("success" if ok else "error", msg)

        if st.session_state.ingest_status:
            level, msg = st.session_state.ingest_status
            if level == "success":
                st.success(msg)
            else:
                st.error(msg)


def render_citations(citations: list[dict]) -> None:
    """Render filterable, expandable citation cards with on-demand chunk lookup."""
    st.subheader("Citations 🏷️")

    if not citations:
        st.info("No citations returned for this query.")
        return

    sources = sorted({c.get("source_file") for c in citations if c.get("source_file")})
    if len(sources) > 1:
        options = ["ALL"] + sources
        current = st.session_state.source_filter
        if current not in options:
            current = "ALL"

        st.session_state.source_filter = st.selectbox(
            "Filter citations by source file",
            options=options,
            index=options.index(current),
        )
    else:
        st.session_state.source_filter = "ALL"

    active_filter = st.session_state.source_filter
    filtered = (
        citations
        if active_filter == "ALL"
        else [c for c in citations if c.get("source_file") == active_filter]
    )

    for idx, citation in enumerate(filtered, start=1):
        source_file = citation.get("source_file") or "Unknown Sources"
        section = citation.get("section") or "General"
        chunk_id = citation.get("chunk_id") or ""
        is_chunk_grounded = bool(citation.get("grounded", citation.get("is_grounded", False)))
        grounding_label = "✅ Grounded" if is_chunk_grounded else "⚠️ Not Grounded"

        header = f"{idx}. [{source_file}] · {section} · {grounding_label}"

        with st.expander(header, expanded=False):
            st.caption(f"Chunk ID: `{chunk_id or 'N/A'}`")
            st.write(f"**Source:** {source_file}")
            st.write(f"**Section:** {section}")
            st.write(f"**Grounded:** {is_chunk_grounded}")

            if not chunk_id:
                st.warning("Missing chunk_id; cannot fetch chunk text.")
                continue

            with st.spinner("Loading chunk text..."):
                passage = fetch_chunk_text(chunk_id)

            st.divider()
            if passage is None:
                st.warning("Unable to load chunk text right now. Try expanding again.")
            elif passage == "":
                st.info("Chunk text is empty.")
            else:
                st.write(passage)


def render_query_section() -> None:
    """Render the question form, answer panel, and citation cards."""
    st.title("SOP Knowledge Assistant 📄")

    col_q, col_k, col_src = st.columns([4, 1, 2])
    with col_q:
        question = st.text_input("Ask a question about your SOPs or policies")
    with col_k:
        top_k = st.number_input("Top K", min_value=1, max_value=50, value=5, step=1)
    with col_src:
        source_choices = ["ALL"] + st.session_state.ingested_sources
        selected_source = st.selectbox("Source filter", options=source_choices)

    if st.button("Ask Question", type="primary"):
        if not question.strip():
            st.warning("Please enter a question first.")
        else:
            source_param = None if selected_source == "ALL" else selected_source
            with st.spinner("Searching SOPs..."):
                ok, result = run_query(question.strip(), int(top_k), source_param)
            if ok and isinstance(result, dict):
                st.session_state.query_result = result
            else:
                st.error(result if isinstance(result, str) else "Unexpected query error.")

    result = st.session_state.query_result
    if isinstance(result, dict):
        st.divider()
        st.subheader("Answer 💡")
        if result.get("is_grounded"):
            st.success("Grounded answer")
        else:
            st.warning("Not grounded in retrieved SOP chunks")

        st.write(result.get("answer", ""))
        render_citations(result.get("citations", []))


def main() -> None:
    """Entry point for the Streamlit application."""
    init_session_state()
    render_sidebar()
    render_query_section()


if __name__ == "__main__":
    main()