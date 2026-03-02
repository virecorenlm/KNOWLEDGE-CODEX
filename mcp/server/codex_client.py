"""
HTTP client wrapping the Knowledge-Codex backend API.
The MCP server never talks to Qdrant or Postgres directly —
everything goes through the backend. Clean separation.
"""
from __future__ import annotations
import logging
from typing import Any, Optional

import httpx

log = logging.getLogger(__name__)


class CodexClient:
    def __init__(self, backend_url: str = "http://backend:8100", timeout: int = 60):
        self.base = backend_url.rstrip("/")
        self.timeout = timeout

    async def health(self) -> dict:
        async with httpx.AsyncClient(timeout=5) as c:
            r = await c.get(f"{self.base}/health")
            r.raise_for_status()
            return r.json()

    async def query(
        self,
        query: str,
        top_k: int = 8,
        source_type: Optional[str] = None,
        min_score: float = 0.0,
    ) -> dict:
        """Semantic search across all stored memory."""
        async with httpx.AsyncClient(timeout=self.timeout) as c:
            r = await c.post(f"{self.base}/api/query", json={
                "query": query,
                "top_k": top_k,
                "source_type": source_type,
                "min_score": min_score,
            })
            r.raise_for_status()
            return r.json()

    async def ingest(
        self,
        text: str,
        source: str = "vire",
        source_type: str = "txt",
        tags: list[str] = [],
        metadata: dict = {},
    ) -> dict:
        """Write new content into the Codex."""
        async with httpx.AsyncClient(timeout=self.timeout) as c:
            r = await c.post(f"{self.base}/api/ingest", json={
                "text": text,
                "source": source,
                "source_type": source_type,
                "tags": tags,
                "metadata": metadata,
            })
            r.raise_for_status()
            return r.json()

    async def list_memory(
        self,
        source_type: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict]:
        """List stored memory items."""
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if source_type:
            params["source_type"] = source_type
        async with httpx.AsyncClient(timeout=self.timeout) as c:
            r = await c.get(f"{self.base}/api/memory", params=params)
            r.raise_for_status()
            return r.json()

    async def memory_count(self) -> int:
        async with httpx.AsyncClient(timeout=self.timeout) as c:
            r = await c.get(f"{self.base}/api/memory/count/total")
            r.raise_for_status()
            return r.json().get("count", 0)

    async def get_memory_item(self, memory_id: str) -> dict:
        async with httpx.AsyncClient(timeout=self.timeout) as c:
            r = await c.get(f"{self.base}/api/memory/{memory_id}")
            r.raise_for_status()
            return r.json()

    async def wait_for_backend(self, retries: int = 20, delay: float = 3.0):
        import asyncio
        log.info(f"Waiting for Codex backend at {self.base}...")
        for i in range(retries):
            try:
                await self.health()
                log.info("✓ Backend ready")
                return
            except Exception:
                log.debug(f"Backend not ready ({i+1}/{retries}), retrying in {delay}s...")
                await asyncio.sleep(delay)
        raise RuntimeError(f"Backend not reachable after {retries * delay}s")
