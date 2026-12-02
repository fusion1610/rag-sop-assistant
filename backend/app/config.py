import os
from pathlib import Path
from dotenv import load_dotenv

# Resolve paths relative to backend/ so ChromaDB stays anchored regardless of cwd
BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent

# Load .env from backend directory (falls back to default search if present)
load_dotenv(BACKEND_DIR / ".env")

class Settings:
    """Central configuration for the SOP & Policy RAG backend."""

    def __init__(self) -> None:
        
        gemini_api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
        
        if not gemini_api_key:
            raise ValueError(
                "GEMINI_API_KEY is missing or empty. Set it in your .env file or environment before starting the server."
            )
        
        self.gemini_api_key: str = gemini_api_key

        raw_db_path = os.getenv("CHROMA_DB_PATH", str(BACKEND_DIR / "data" / "chroma_db"))
        db_path = Path(raw_db_path)

        if not db_path.is_absolute():
            db_path = (PROJECT_ROOT / db_path).resolve()

        self.chroma_db_path: str = str(db_path)

        self.collection_name: str = os.getenv("CHROMA_COLLECTION_NAME", "sop_policies")
        self.embedding_model: str = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
        self.generation_model: str = os.getenv("GEMINI_GENERATION_MODEL", "gemini-3.5-flash-lite")

settings = Settings()