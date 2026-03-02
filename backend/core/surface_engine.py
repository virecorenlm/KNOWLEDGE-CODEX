"""
The Semantic Surface Engine.

This is the heart of the Codex — the piece that makes it more than a search engine.

When you query something, it doesn't just find similar content.
It looks for connections you haven't consciously made yet — ideas you were
thinking about weeks ago that relate to what you're thinking about right now.

"Hey — 3 weeks ago you were working on X. What you're asking now is the same problem."

That's the surface engine.
"""
from __future__ import annotations
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID

from backend.core.config import CodexConfig
from backend.models.schemas import QueryResult, SurfaceEvent
from backend.services.qdrant_service import QdrantService
from backend.services.postgres_service import PostgresService

log = logging.getLogger(__name__)


class SurfaceEngine:
    """
    Finds hidden connections between past thoughts and present queries.
    """

    def __init__(self, cfg: CodexConfig, qdrant: QdrantService, postgres: PostgresService):
        self.cfg = cfg
        self.qdrant = qdrant
        self.postgres = postgres

    async def search(
        self,
        query_vector: list[float],
        query_text: str,
        top_k: int = 5,
        source_type: Optional[str] = None,
        min_score: float = 0.0,
    ) -> list[QueryResult]:
        """
        Semantic search across all stored memory.
        Returns ranked results with metadata.
        """
        raw = await self.qdrant.search(
            vector=query_vector,
            top_k=top_k,
            source_type=source_type,
            min_score=min_score,
        )

        results = []
        for r in raw:
            # Try to get ingested_at from Postgres for richer context
            ingested_at = None
            memory_id = None
            if r.get("memory_id"):
                try:
                    mem = await self.postgres.get_memory_item(UUID(r["memory_id"]))
                    if mem:
                        ingested_at = mem.get("ingested_at")
                        memory_id = mem.get("id")
                except Exception:
                    pass

            results.append(QueryResult(
                memory_id=memory_id,
                qdrant_id=r["qdrant_id"],
                score=r["score"],
                content=r.get("content", ""),
                source=r.get("source", ""),
                source_type=r.get("source_type", ""),
                summary=r.get("summary"),
                tags=r.get("tags", []),
                ingested_at=ingested_at,
            ))

        return results

    async def surface_connections(
        self,
        query_text: str,
        results: list[QueryResult],
    ) -> list[SurfaceEvent]:
        """
        Look at search results and surface ones that are notably old
        or from a different context — things you may have forgotten about
        but are clearly related to what you're thinking about now.
        """
        if not self.cfg.surface_enabled:
            return []

        surface_events = []
        now = datetime.now(timezone.utc)
        threshold = self.cfg.surface_threshold

        for result in results:
            # Only surface if score is high enough to be genuinely related
            if result.score < threshold:
                continue

            if result.ingested_at is None:
                continue

            # Make sure ingested_at is timezone-aware
            ingested_at = result.ingested_at
            if ingested_at.tzinfo is None:
                ingested_at = ingested_at.replace(tzinfo=timezone.utc)

            age = now - ingested_at
            message = self._build_surface_message(result, age, query_text)

            if message:
                surface_events.append(SurfaceEvent(
                    memory_id=result.memory_id,
                    content=result.content,
                    source=result.source,
                    score=result.score,
                    ingested_at=result.ingested_at,
                    message=message,
                ))

        # Log surface event to Postgres
        if surface_events:
            try:
                ids = [e.memory_id for e in surface_events if e.memory_id]
                await self.postgres.log_surface_event(query_text, ids)
            except Exception as e:
                log.warning(f"Failed to log surface event: {e}")

        return surface_events

    def _build_surface_message(
        self,
        result: QueryResult,
        age: timedelta,
        query_text: str,
    ) -> Optional[str]:
        """
        Build a human-readable surface message.
        Only surfaces if the memory is old enough to be "forgotten."
        """
        days = age.days
        user = self.cfg.identity_user

        if days < 1:
            return None  # Too recent — not a hidden connection

        if days == 1:
            time_str = "yesterday"
        elif days < 7:
            time_str = f"{days} days ago"
        elif days < 14:
            time_str = "last week"
        elif days < 30:
            time_str = f"{days // 7} weeks ago"
        elif days < 60:
            time_str = "last month"
        else:
            time_str = f"{days // 30} months ago"

        source_label = result.source.split("/")[-1] if "/" in result.source else result.source

        return (
            f"{time_str}, you were working on '{source_label}' — "
            f"this may be the same problem you're asking about now."
        )
