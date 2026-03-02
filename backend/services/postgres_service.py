from __future__ import annotations
import logging
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

import asyncpg

from backend.core.config import CodexConfig

log = logging.getLogger(__name__)


class PostgresService:
    """
    Async PostgreSQL client using asyncpg directly.
    Handles memory items, connections, ingest log, and surface events.
    """

    def __init__(self, cfg: CodexConfig):
        self.cfg = cfg
        self._pool: Optional[asyncpg.Pool] = None

    async def connect(self):
        """Create connection pool."""
        self._pool = await asyncpg.create_pool(
            host=self.cfg.postgres_host,
            port=self.cfg.postgres_port,
            database=self.cfg.postgres_db,
            user=self.cfg.postgres_user,
            password=self.cfg.postgres_password,
            min_size=2,
            max_size=10,
        )
        log.info("PostgreSQL pool created")

    async def disconnect(self):
        if self._pool:
            await self._pool.close()

    @property
    def pool(self) -> asyncpg.Pool:
        if not self._pool:
            raise RuntimeError("PostgreSQL pool not initialized. Call connect() first.")
        return self._pool

    # ── Memory Items ────────────────────────────────────────────────

    async def insert_memory_item(
        self,
        source: str,
        source_type: str,
        content: str,
        qdrant_id: Optional[str] = None,
        summary: Optional[str] = None,
        tags: list[str] = [],
        created_at: Optional[datetime] = None,
        metadata: dict = {},
    ) -> UUID:
        """Insert a memory item and return its UUID."""
        import json
        row = await self.pool.fetchrow(
            """
            INSERT INTO memory_items
                (source, source_type, content, qdrant_id, summary, tags, created_at, metadata)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            RETURNING id
            """,
            source,
            source_type,
            content,
            qdrant_id,
            summary,
            tags,
            created_at,
            json.dumps(metadata),
        )
        return row["id"]

    async def update_qdrant_id(self, memory_id: UUID, qdrant_id: str):
        await self.pool.execute(
            "UPDATE memory_items SET qdrant_id = $1 WHERE id = $2",
            qdrant_id,
            memory_id,
        )

    async def get_memory_item(self, memory_id: UUID) -> Optional[dict]:
        row = await self.pool.fetchrow(
            "SELECT * FROM memory_items WHERE id = $1", memory_id
        )
        return dict(row) if row else None

    async def list_memory_items(
        self,
        source_type: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict]:
        if source_type:
            rows = await self.pool.fetch(
                "SELECT * FROM memory_items WHERE source_type = $1 ORDER BY ingested_at DESC LIMIT $2 OFFSET $3",
                source_type, limit, offset,
            )
        else:
            rows = await self.pool.fetch(
                "SELECT * FROM memory_items ORDER BY ingested_at DESC LIMIT $1 OFFSET $2",
                limit, offset,
            )
        return [dict(r) for r in rows]

    async def count_memory_items(self) -> int:
        row = await self.pool.fetchrow("SELECT COUNT(*) as cnt FROM memory_items")
        return row["cnt"]

    async def delete_memory_item(self, memory_id: UUID):
        await self.pool.execute(
            "DELETE FROM memory_items WHERE id = $1", memory_id
        )

    # ── Ingest Log ───────────────────────────────────────────────────

    async def log_ingest_start(self, file_path: str, file_hash: str) -> UUID:
        row = await self.pool.fetchrow(
            """
            INSERT INTO ingest_log (file_path, file_hash, status, started_at)
            VALUES ($1, $2, 'processing', NOW())
            RETURNING id
            """,
            file_path, file_hash,
        )
        return row["id"]

    async def log_ingest_done(self, log_id: UUID):
        await self.pool.execute(
            "UPDATE ingest_log SET status = 'done', completed_at = NOW() WHERE id = $1",
            log_id,
        )

    async def log_ingest_failed(self, log_id: UUID, error: str):
        await self.pool.execute(
            "UPDATE ingest_log SET status = 'failed', error = $1, completed_at = NOW() WHERE id = $2",
            error, log_id,
        )

    async def already_ingested(self, file_hash: str) -> bool:
        """Check if a file with this hash has already been successfully ingested."""
        row = await self.pool.fetchrow(
            "SELECT id FROM ingest_log WHERE file_hash = $1 AND status = 'done' LIMIT 1",
            file_hash,
        )
        return row is not None

    # ── Surface Events ───────────────────────────────────────────────

    async def log_surface_event(self, query: str, surfaced_ids: list[UUID]):
        import json
        await self.pool.execute(
            """
            INSERT INTO surface_events (query, surfaced_ids)
            VALUES ($1, $2::uuid[])
            """,
            query,
            surfaced_ids,
        )

    # ── Connections ──────────────────────────────────────────────────

    async def insert_connection(
        self,
        source_id: UUID,
        target_id: UUID,
        similarity: float,
        connection_type: str = "semantic",
        note: Optional[str] = None,
    ):
        await self.pool.execute(
            """
            INSERT INTO connections (source_id, target_id, similarity, connection_type, note)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT DO NOTHING
            """,
            source_id, target_id, similarity, connection_type, note,
        )

    # ── Health ───────────────────────────────────────────────────────

    async def health_check(self) -> bool:
        try:
            await self.pool.fetchval("SELECT 1")
            return True
        except Exception:
            return False
