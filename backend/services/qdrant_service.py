from __future__ import annotations
import logging
import uuid
from typing import Optional

from qdrant_client import AsyncQdrantClient
from qdrant_client.http import models as qmodels

from backend.core.config import CodexConfig

log = logging.getLogger(__name__)

VECTOR_SIZE = 768  # nomic-embed-text output dimension


class QdrantService:
    """
    Async wrapper around Qdrant.
    Handles collection init, upsert, and semantic search.
    """

    def __init__(self, cfg: CodexConfig):
        self.cfg = cfg
        self.client = AsyncQdrantClient(
            host=cfg.qdrant_host,
            port=cfg.qdrant_port,
        )
        self.collection = cfg.qdrant_collection

    async def init_collection(self):
        """Create collection if it doesn't exist."""
        try:
            existing = await self.client.get_collections()
            names = [c.name for c in existing.collections]

            if self.collection not in names:
                await self.client.create_collection(
                    collection_name=self.collection,
                    vectors_config=qmodels.VectorParams(
                        size=VECTOR_SIZE,
                        distance=qmodels.Distance.COSINE,
                    ),
                )
                log.info(f"Created Qdrant collection: {self.collection}")
            else:
                log.info(f"Qdrant collection exists: {self.collection}")
        except Exception as e:
            log.error(f"Qdrant init_collection failed: {e}")
            raise

    async def upsert(
        self,
        vector: list[float],
        memory_id: str,
        content: str,
        source: str,
        source_type: str,
        tags: list[str] = [],
        metadata: dict = {},
    ) -> str:
        """Store a vector with payload. Returns the Qdrant point ID."""
        point_id = str(uuid.uuid4())

        await self.client.upsert(
            collection_name=self.collection,
            points=[
                qmodels.PointStruct(
                    id=point_id,
                    vector=vector,
                    payload={
                        "memory_id": memory_id,
                        "content": content,
                        "source": source,
                        "source_type": source_type,
                        "tags": tags,
                        **metadata,
                    },
                )
            ],
        )
        return point_id

    async def search(
        self,
        vector: list[float],
        top_k: int = 5,
        source_type: Optional[str] = None,
        min_score: float = 0.0,
    ) -> list[dict]:
        """
        Semantic search. Returns list of result dicts with score + payload.
        Optionally filter by source_type.
        """
        query_filter = None
        if source_type:
            query_filter = qmodels.Filter(
                must=[
                    qmodels.FieldCondition(
                        key="source_type",
                        match=qmodels.MatchValue(value=source_type),
                    )
                ]
            )

        results = await self.client.search(
            collection_name=self.collection,
            query_vector=vector,
            limit=top_k,
            query_filter=query_filter,
            score_threshold=min_score if min_score > 0 else None,
        )

        return [
            {
                "qdrant_id": str(r.id),
                "score": r.score,
                **r.payload,
            }
            for r in results
        ]

    async def count(self) -> int:
        """Return total number of vectors in collection."""
        try:
            info = await self.client.get_collection(self.collection)
            return info.points_count or 0
        except Exception:
            return 0

    async def delete(self, qdrant_id: str):
        """Remove a point by ID."""
        await self.client.delete(
            collection_name=self.collection,
            points_selector=qmodels.PointIdsList(points=[qdrant_id]),
        )

    async def health_check(self) -> bool:
        try:
            await self.client.get_collections()
            return True
        except Exception:
            return False
