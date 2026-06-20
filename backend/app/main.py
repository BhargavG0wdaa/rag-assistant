"""
FastAPI application entry point for RAG Pipeline backend.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.auth import auth_router
from app.data import data_router
from app.chat import chat_router
from app.config import API_HOST, API_PORT, FRONTEND_URL, validate_config
from app.db.database import create_pool, close_pool
from app.db.init_db import init_db


# ── Lifespan (replaces deprecated on_event) ──────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print("=" * 60)
    print("🚀 RAG Pipeline API Starting...")
    print("=" * 60)

    validate_config()

    # Initialise MySQL pool & tables
    await create_pool()
    await init_db()

    print(f"\n✅ API ready at http://{API_HOST}:{API_PORT}")
    print(f"📖 Docs available at http://{API_HOST}:{API_PORT}/docs")
    print("=" * 60)

    yield  # ← app is running

    # Shutdown
    await close_pool()
    print("\n🛑 RAG Pipeline API shutting down...")


# ── Create FastAPI app ────────────────────────────────────────
app = FastAPI(
    title="RAG Phase 1 Pipeline API",
    description="API for running the RAG knowledge base building pipeline",
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        FRONTEND_URL,
        "http://localhost:8501",
        "http://127.0.0.1:8501",
        "http://localhost:5173",   # Vite dev server
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────
app.include_router(router, prefix="/pipeline", tags=["pipeline"])
app.include_router(auth_router)
app.include_router(data_router)
app.include_router(chat_router)


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "RAG Pipeline API",
        "version": "1.0.0",
    }


@app.get("/health")
async def health():
    """Detailed health check."""
    config_valid = validate_config()
    return {
        "status": "healthy" if config_valid else "degraded",
        "config_valid": config_valid,
    }


# For running with uvicorn directly
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=API_HOST, port=API_PORT)
