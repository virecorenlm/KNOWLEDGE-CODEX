import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml


class CodexConfig:
    """
    Loads config/codex.yaml (or codex.example.yaml as fallback).
    All env vars override config file values.
    """

    def __init__(self, config_path: str = None):
        self._data = self._load(config_path)

    def _load(self, config_path: str = None) -> dict:
        search = [
            config_path,
            "/app/config/codex.yaml",
            "/app/config/codex.example.yaml",
            "config/codex.yaml",
            "config/codex.example.yaml",
        ]
        for path in search:
            if path and Path(path).exists():
                with open(path) as f:
                    return yaml.safe_load(f) or {}
        return {}

    def get(self, *keys: str, default: Any = None) -> Any:
        node = self._data
        for key in keys:
            if not isinstance(node, dict):
                return default
            node = node.get(key, default)
        return node

    # ── convenience properties ──────────────────

    @property
    def qdrant_host(self) -> str:
        return os.getenv("QDRANT_HOST") or self.get("qdrant", "host", default="qdrant")

    @property
    def qdrant_port(self) -> int:
        return int(os.getenv("QDRANT_PORT") or self.get("qdrant", "port", default=6333))

    @property
    def qdrant_collection(self) -> str:
        return self.get("qdrant", "collections", "memory", default="codex_memory")

    @property
    def postgres_host(self) -> str:
        return os.getenv("POSTGRES_HOST") or self.get("postgres", "host", default="postgres")

    @property
    def postgres_port(self) -> int:
        return int(os.getenv("POSTGRES_PORT") or self.get("postgres", "port", default=5432))

    @property
    def postgres_db(self) -> str:
        return os.getenv("POSTGRES_DB") or self.get("postgres", "db", default="codex")

    @property
    def postgres_user(self) -> str:
        return os.getenv("POSTGRES_USER") or self.get("postgres", "user", default="codex")

    @property
    def postgres_password(self) -> str:
        return os.getenv("POSTGRES_PASSWORD") or "codexsecret"

    @property
    def postgres_dsn(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def ollama_url(self) -> str:
        return os.getenv("OLLAMA_URL") or self.get("ollama", "url", default="http://ollama:11434")

    @property
    def ollama_model(self) -> str:
        return self.get("ollama", "models", "default", default="mistral")

    @property
    def ollama_embedding_model(self) -> str:
        return self.get("ollama", "models", "embedding", default="nomic-embed-text")

    @property
    def ollama_timeout(self) -> int:
        return int(self.get("ollama", "timeout", default=120))

    @property
    def surface_enabled(self) -> bool:
        return self.get("surface", "enabled", default=True)

    @property
    def surface_threshold(self) -> float:
        return float(self.get("surface", "similarity_threshold", default=0.78))

    @property
    def surface_max_results(self) -> int:
        return int(self.get("surface", "max_results", default=5))

    @property
    def chunk_size(self) -> int:
        return int(self.get("ingest", "chunk_size", default=512))

    @property
    def chunk_overlap(self) -> int:
        return int(self.get("ingest", "chunk_overlap", default=64))

    @property
    def log_level(self) -> str:
        return self.get("logging", "level", default="INFO").upper()

    @property
    def identity_name(self) -> str:
        return self.get("identity", "name", default="Codex")

    @property
    def identity_user(self) -> str:
        return self.get("identity", "user", default="User")


@lru_cache(maxsize=1)
def get_config() -> CodexConfig:
    return CodexConfig()
