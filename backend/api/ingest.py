from __future__ import annotations
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from backend.core.chunker import smart_chunk
from backend.core.config import CodexConfig, get_config
from backend.models.schemas import IngestRequest, IngestResponse
from backend.services.deps import get_ollama, get_postgres, get_qdrant
from backend.services.ollama_service import OllamaService
from backend.services.postgres_service import PostgresService
from backend.services.qdrant_service import QdrantService

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/ingest", tags=["ingest"])


@router.post("", response_model=IngestResponse)
async def ingest_text(
    req: IngestRequest,
    cfg: CodexConfig = Depends(get_config),
    qdrant: QdrantService = Depends(get_qdrant),
    postgres: PostgresService = Depends(get_postgres),
    ollama: OllamaService = Depends(get_ollama),
):
    """
    Ingest raw text into the Codex.
    Chunks → embeds → stores in Qdrant + Postgres.
    Optionally generates summary and tags via Ollama.
    """
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    chunks = smart_chunk(req.text, cfg.chunk_size, cfg.chunk_overlap)
    if not chunks:
        raise HTTPException(status_code=400, detail="No content to ingest after chunking")

    log.info(f"Ingesting {len(chunks)} chunks from source: {req.source}")

    stored = 0
    last_memory_id = None
    last_qdrant_id = None

    # Generate summary + tags for the full text (not per chunk)
    summary: Optional[str] = None
    tags: list[str] = req.tags.copy()

    try:
        summary = await ollama.summarize(req.text)
        if not tags:
            tags = await ollama.extract_tags(req.text)
    except Exception as e:
        log.warning(f"AI enrichment failed (non-fatal): {e}")

    for i, chunk in enumerate(chunks):
        try:
            # Embed the chunk
            vector = await ollama.embed(chunk)

            # Store in Postgres first to get memory_id
            memory_id = await postgres.insert_memory_item(
                source=req.source,
                source_type=req.source_type,
                content=chunk,
                summary=summary if i == 0 else None,  # summary only on first chunk
                tags=tags,
                metadata={**req.metadata, "chunk_index": i, "total_chunks": len(chunks)},
            )

            # Store vector in Qdrant
            qdrant_id = await qdrant.upsert(
                vector=vector,
                memory_id=str(memory_id),
                content=chunk,
                source=req.source,
                source_type=req.source_type,
                tags=tags,
                metadata={"chunk_index": i},
            )

            # Update Postgres record with Qdrant ID
            await postgres.update_qdrant_id(memory_id, qdrant_id)

            stored += 1
            last_memory_id = memory_id
            last_qdrant_id = qdrant_id

        except Exception as e:
            log.error(f"Failed to store chunk {i}: {e}")
            continue

    if stored == 0:
        raise HTTPException(status_code=500, detail="All chunks failed to store")

    return IngestResponse(
        success=True,
        memory_id=last_memory_id,
        qdrant_id=last_qdrant_id,
        chunks_stored=stored,
        message=f"Ingested {stored}/{len(chunks)} chunks from '{req.source}'",
    )
