from __future__ import annotations
import logging

from fastapi import APIRouter, Depends

from backend.models.schemas import HealthResponse, ServiceStatus
from backend.services.deps import get_ollama, get_postgres, get_qdrant
from backend.services.ollama_service import OllamaService
from backend.services.postgres_service import PostgresService
from backend.services.qdrant_service import QdrantService

log = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health(
    qdrant: QdrantService = Depends(get_qdrant),
    postgres: PostgresService = Depends(get_postgres),
    ollama: OllamaService = Depends(get_ollama),
):
    """Check status of all services."""
    checks = await _run_checks(qdrant, postgres, ollama)
    overall = "ok" if all(s.status == "ok" for s in checks) else "degraded"

    memory_count = 0
    try:
        memory_count = await postgres.count_memory_items()
    except Exception:
        pass

    return HealthResponse(
        status=overall,
        services=checks,
        memory_count=memory_count,
    )


@router.get("/")
async def root():
    return {
        "name": "Knowledge-Codex",
        "version": "0.1.0",
        "status": "running",
        "docs": "/docs",
    }


async def _run_checks(qdrant, postgres, ollama) -> list[ServiceStatus]:
    services = []

    # Qdrant
    try:
        ok = await qdrant.health_check()
        count = await qdrant.count() if ok else 0
        services.append(ServiceStatus(
            name="qdrant",
            status="ok" if ok else "down",
            detail=f"{count} vectors" if ok else None,
        ))
    except Exception as e:
        services.append(ServiceStatus(name="qdrant", status="down", detail=str(e)))

    # Postgres
    try:
        ok = await postgres.health_check()
        services.append(ServiceStatus(
            name="postgres",
            status="ok" if ok else "down",
        ))
    except Exception as e:
        services.append(ServiceStatus(name="postgres", status="down", detail=str(e)))

    # Ollama
    try:
        ok = await ollama.health_check()
        models = await ollama.list_models() if ok else []
        services.append(ServiceStatus(
            name="ollama",
            status="ok" if ok else "down",
            detail=f"models: {', '.join(models[:3])}" if models else "no models loaded",
        ))
    except Exception as e:
        services.append(ServiceStatus(name="ollama", status="down", detail=str(e)))

    return services
