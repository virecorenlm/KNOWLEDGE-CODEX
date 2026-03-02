"""
Knowledge-Codex — Backend
FastAPI application entry point.
"""
from __future__ import annotations
import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.core.config import get_config
from backend.services.deps import get_ollama, get_postgres, get_qdrant

# ── Logging setup ────────────────────────────────────────────────────
cfg = get_config()

logging.basicConfig(
    level=getattr(logging, cfg.log_level, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S",
    stream=sys.stdout,
)
log = logging.getLogger("codex")


# ── Lifespan — startup + shutdown ────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("━" * 50)
    log.info(f"  Knowledge-Codex starting up")
    log.info(f"  Identity: {cfg.identity_name} / User: {cfg.identity_user}")
    log.info("━" * 50)

    # Initialize services
    postgres = get_postgres()
    qdrant = get_qdrant()

    try:
        await postgres.connect()
        log.info("✓ PostgreSQL connected")
    except Exception as e:
        log.error(f"✗ PostgreSQL failed: {e}")

    try:
        await qdrant.init_collection()
        log.info(f"✓ Qdrant ready — collection: {qdrant.collection}")
    except Exception as e:
        log.error(f"✗ Qdrant failed: {e}")

    log.info("✓ Codex is ready")
    log.info("━" * 50)

    yield  # ← app runs here

    # Shutdown
    log.info("Shutting down...")
    await postgres.disconnect()
    log.info("✓ PostgreSQL disconnected")


# ── App ──────────────────────────────────────────────────────────────
app = FastAPI(
    title="Knowledge-Codex",
    description="A self-hosted, AI-augmented personal intelligence layer.",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — allow frontend dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",  # Vite dev
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routes ───────────────────────────────────────────────────────────
from backend.api.health import router as health_router
from backend.api.ingest import router as ingest_router
from backend.api.memory import router as memory_router
from backend.api.query import router as query_router
from backend.api.voice import router as voice_router

app.include_router(health_router)
app.include_router(ingest_router)
app.include_router(query_router)
app.include_router(memory_router)
app.include_router(voice_router)
