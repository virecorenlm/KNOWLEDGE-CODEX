"""
Backend API client for the ingest engine.
The ingest service is a separate container — it calls the backend over HTTP.
This keeps the architecture clean: ingest doesn't touch Qdrant or Postgres directly.
"""
from __future__ import annotations
import logging
from pathlib import Path
from typing import Optional

import httpx

log = logging.getLogger(__name__)

DEFAULT_BACKEND_URL = "http://backend:8100"
DEFAULT_TIMEOUT = 120  # embeddings can be slow on first call


class BackendClient:
    def __init__(self, backend_url: str = DEFAULT_BACKEND_URL, timeout: int = DEFAULT_TIMEOUT):
        self.base = backend_url.rstrip("/")
        self.timeout = timeout

    async def ingest_text(
        self,
        text: str,
        source: str,
        source_type: str,
        tags: list[str] = [],
        metadata: dict = {},
    ) -> dict:
        """
        POST /api/ingest — send text to backend for chunking + embedding + storage.
        Returns the ingest response dict.
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base}/api/ingest",
                json={
                    "text": text,
                    "source": source,
                    "source_type": source_type,
                    "tags": tags,
                    "metadata": metadata,
                },
            )
            response.raise_for_status()
            return response.json()

    async def health_check(self) -> bool:
        """Check if backend is reachable and healthy."""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{self.base}/health")
                data = response.json()
                return data.get("status") in ("ok", "degraded")
        except Exception:
            return False

    async def wait_for_backend(self, retries: int = 30, delay: float = 2.0):
        """
        Block until backend is reachable.
        Called at ingest engine startup — backend may still be initializing.
        """
        import asyncio
        log.info(f"Waiting for backend at {self.base}...")
        for i in range(retries):
            if await self.health_check():
                log.info("✓ Backend is ready")
                return
            log.debug(f"Backend not ready yet ({i+1}/{retries}), retrying in {delay}s...")
            await asyncio.sleep(delay)
        raise RuntimeError(f"Backend did not become ready after {retries * delay}s")
