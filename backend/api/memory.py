from __future__ import annotations
import logging
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.models.schemas import MemoryItemResponse
from backend.services.deps import get_postgres, get_qdrant
from backend.services.postgres_service import PostgresService
from backend.services.qdrant_service import QdrantService

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/memory", tags=["memory"])


@router.get("", response_model=list[MemoryItemResponse])
async def list_memory(
    source_type: Optional[str] = Query(None, description="Filter by source type"),
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    postgres: PostgresService = Depends(get_postgres),
):
    """List stored memory items, newest first."""
    rows = await postgres.list_memory_items(
        source_type=source_type,
        limit=limit,
        offset=offset,
    )
    return [MemoryItemResponse(**r) for r in rows]


@router.get("/{memory_id}", response_model=MemoryItemResponse)
async def get_memory_item(
    memory_id: UUID,
    postgres: PostgresService = Depends(get_postgres),
):
    """Get a single memory item by ID."""
    row = await postgres.get_memory_item(memory_id)
    if not row:
        raise HTTPException(status_code=404, detail="Memory item not found")
    return MemoryItemResponse(**row)


@router.delete("/{memory_id}")
async def delete_memory_item(
    memory_id: UUID,
    postgres: PostgresService = Depends(get_postgres),
    qdrant: QdrantService = Depends(get_qdrant),
):
    """Delete a memory item from both Postgres and Qdrant."""
    row = await postgres.get_memory_item(memory_id)
    if not row:
        raise HTTPException(status_code=404, detail="Memory item not found")

    # Delete from Qdrant if we have the ID
    if row.get("qdrant_id"):
        try:
            await qdrant.delete(row["qdrant_id"])
        except Exception as e:
            log.warning(f"Qdrant delete failed (non-fatal): {e}")

    await postgres.delete_memory_item(memory_id)
    return {"deleted": True, "memory_id": str(memory_id)}


@router.get("/count/total")
async def memory_count(postgres: PostgresService = Depends(get_postgres)):
    """Return total number of memory items."""
    count = await postgres.count_memory_items()
    return {"count": count}
