"""
Dependency injection for FastAPI.
All services are singletons held here and injected via Depends().
"""
from __future__ import annotations

from backend.core.config import get_config
from backend.services.ollama_service import OllamaService
from backend.services.postgres_service import PostgresService
from backend.services.qdrant_service import QdrantService

_cfg = get_config()

# Singletons — initialized once at startup
_qdrant: QdrantService = QdrantService(_cfg)
_postgres: PostgresService = PostgresService(_cfg)
_ollama: OllamaService = OllamaService(_cfg)


def get_qdrant() -> QdrantService:
    return _qdrant


def get_postgres() -> PostgresService:
    return _postgres


def get_ollama() -> OllamaService:
    return _ollama
