from __future__ import annotations
from datetime import datetime
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


# ─────────────────────────────────────────────
# Memory
# ─────────────────────────────────────────────

class MemoryItem(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    source: str
    source_type: str                        # pdf, md, txt, terminal, conversation
    content: str
    summary: Optional[str] = None
    tags: list[str] = []
    qdrant_id: Optional[str] = None
    ingested_at: datetime = Field(default_factory=datetime.utcnow)
    created_at: Optional[datetime] = None
    metadata: dict[str, Any] = {}


class MemoryItemCreate(BaseModel):
    source: str
    source_type: str
    content: str
    summary: Optional[str] = None
    tags: list[str] = []
    created_at: Optional[datetime] = None
    metadata: dict[str, Any] = {}


class MemoryItemResponse(BaseModel):
    id: UUID
    source: str
    source_type: str
    content: str
    summary: Optional[str]
    tags: list[str]
    ingested_at: datetime
    metadata: dict[str, Any]

    class Config:
        from_attributes = True


# ─────────────────────────────────────────────
# Ingest
# ─────────────────────────────────────────────

class IngestRequest(BaseModel):
    text: str
    source: str = "manual"
    source_type: str = "txt"
    tags: list[str] = []
    metadata: dict[str, Any] = {}


class IngestResponse(BaseModel):
    success: bool
    memory_id: Optional[UUID] = None
    qdrant_id: Optional[str] = None
    chunks_stored: int = 0
    message: str = ""


class FileIngestStatus(BaseModel):
    file_path: str
    file_hash: str
    status: str                             # pending, processing, done, failed
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


# ─────────────────────────────────────────────
# Query & Search
# ─────────────────────────────────────────────

class QueryRequest(BaseModel):
    query: str
    top_k: int = 5
    source_type: Optional[str] = None      # filter by type
    min_score: float = 0.0


class QueryResult(BaseModel):
    memory_id: Optional[UUID]
    qdrant_id: str
    score: float
    content: str
    source: str
    source_type: str
    summary: Optional[str]
    tags: list[str]
    ingested_at: Optional[datetime]


class QueryResponse(BaseModel):
    query: str
    results: list[QueryResult]
    total: int
    surface_events: list[SurfaceEvent] = []


# ─────────────────────────────────────────────
# Surface Engine
# ─────────────────────────────────────────────

class SurfaceEvent(BaseModel):
    memory_id: Optional[UUID]
    content: str
    source: str
    score: float
    ingested_at: Optional[datetime]
    message: str                            # "3 weeks ago you were thinking about..."


class ConnectionCreate(BaseModel):
    source_id: UUID
    target_id: UUID
    similarity: float
    connection_type: str = "semantic"
    note: Optional[str] = None


# ─────────────────────────────────────────────
# Health & Status
# ─────────────────────────────────────────────

class ServiceStatus(BaseModel):
    name: str
    status: str                             # ok, degraded, down
    detail: Optional[str] = None


class HealthResponse(BaseModel):
    status: str                             # ok, degraded
    version: str = "0.1.0"
    services: list[ServiceStatus]
    memory_count: int = 0
