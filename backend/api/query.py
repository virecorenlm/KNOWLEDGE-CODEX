from __future__ import annotations
import logging

from fastapi import APIRouter, Depends, HTTPException

from backend.core.config import CodexConfig, get_config
from backend.core.surface_engine import SurfaceEngine
from backend.models.schemas import QueryRequest, QueryResponse
from backend.services.deps import get_ollama, get_postgres, get_qdrant
from backend.services.ollama_service import OllamaService
from backend.services.postgres_service import PostgresService
from backend.services.qdrant_service import QdrantService

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/query", tags=["query"])


@router.post("", response_model=QueryResponse)
async def query_memory(
    req: QueryRequest,
    cfg: CodexConfig = Depends(get_config),
    qdrant: QdrantService = Depends(get_qdrant),
    postgres: PostgresService = Depends(get_postgres),
    ollama: OllamaService = Depends(get_ollama),
):
    """
    Semantic search across all stored memory.
    Also runs the surface engine to find hidden connections.
    """
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    log.info(f"Query: '{req.query[:80]}...' " if len(req.query) > 80 else f"Query: '{req.query}'")

    # Embed the query
    try:
        query_vector = await ollama.embed(req.query)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Embedding failed: {e}")

    # Run semantic search via surface engine
    engine = SurfaceEngine(cfg, qdrant, postgres)

    results = await engine.search(
        query_vector=query_vector,
        query_text=req.query,
        top_k=req.top_k,
        source_type=req.source_type,
        min_score=req.min_score,
    )

    # Surface hidden connections
    surface_events = await engine.surface_connections(
        query_text=req.query,
        results=results,
    )

    if surface_events:
        log.info(f"Surfaced {len(surface_events)} hidden connection(s)")

    return QueryResponse(
        query=req.query,
        results=results,
        total=len(results),
        surface_events=surface_events,
    )
