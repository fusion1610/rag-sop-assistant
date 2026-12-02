from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes import ingest, query
from app.config import settings


app = FastAPI(
    title="SOP & Policy RAG API",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(ingest.router)
app.include_router(query.router)

@app.get("/health")
def health_check() -> dict[str, str]:
    """Confirm the API server is running."""
    return {"status": "healthy"}