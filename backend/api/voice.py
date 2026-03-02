"""
Voice Query API

Receives transcribed text from the voice pipeline.
Runs semantic search, then asks Ollama to synthesize a spoken response
grounded in the retrieved memories.

This is the RAG (Retrieval-Augmented Generation) endpoint:
  text → embed → Qdrant search → context → Ollama → spoken response
"""
from __future__ import annotations
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.core.config import CodexConfig, get_config
from backend.core.surface_engine import SurfaceEngine
from backend.services.deps import get_ollama, get_postgres, get_qdrant
from backend.services.ollama_service import OllamaService
from backend.services.postgres_service import PostgresService
from backend.services.qdrant_service import QdrantService

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/voice", tags=["voice"])

VOICE_SYSTEM_PROMPT = """You are the Knowledge-Codex — a personal AI assistant with access to {user}'s stored memories and notes.

You are answering a voice query. Your response will be spoken aloud by a TTS system.

Rules for voice responses:
- Be concise — 1-3 sentences max unless the question requires more detail
- Speak naturally — no markdown, no bullet points, no headers
- If you found relevant memories, reference them naturally ("Based on your notes from last week...")
- If no relevant memories found, say so honestly and offer what you can
- Never make up information — only speak from the provided context
- Address {user} by name occasionally to feel personal

Context from memory:
{context}"""


class VoiceQueryRequest(BaseModel):
    text: str
    top_k: int = 5


class VoiceQueryResponse(BaseModel):
    query: str
    response: str
    sources_used: int
    surface_count: int


@router.post("/query", response_model=VoiceQueryResponse)
async def voice_query(
    req: VoiceQueryRequest,
    cfg: CodexConfig = Depends(get_config),
    qdrant: QdrantService = Depends(get_qdrant),
    postgres: PostgresService = Depends(get_postgres),
    ollama: OllamaService = Depends(get_ollama),
):
    """
    RAG voice query endpoint.
    Retrieves relevant memories, then generates a spoken response.
    """
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Query text cannot be empty")

    log.info(f"Voice query: '{req.text}'")

    # Embed query
    try:
        vector = await ollama.embed(req.text)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Embedding failed: {e}")

    # Retrieve relevant memories
    engine = SurfaceEngine(cfg, qdrant, postgres)
    results = await engine.search(
        query_vector=vector,
        query_text=req.text,
        top_k=req.top_k,
        min_score=0.4,
    )

    surface_events = await engine.surface_connections(
        query_text=req.text,
        results=results,
    )

    # Build context for LLM
    if results:
        context_parts = []
        for i, r in enumerate(results[:4], 1):  # cap at 4 for voice brevity
            snippet = r.content[:300].replace('\n', ' ')
            source  = r.source.split('/')[-1] if '/' in r.source else r.source
            context_parts.append(f"[Memory {i} from {source}]: {snippet}")

        # Add surface events to context
        for ev in surface_events[:2]:
            context_parts.append(f"[Surfaced connection — {ev.message}]: {ev.content[:200]}")

        context = "\n\n".join(context_parts)
    else:
        context = "No relevant memories found for this query."

    # Generate spoken response via Ollama
    system = VOICE_SYSTEM_PROMPT.format(
        user=cfg.identity_user,
        context=context,
    )

    try:
        response = await ollama.chat(
            prompt=req.text,
            system=system,
            model=cfg.ollama_model,
        )
    except Exception as e:
        log.error(f"LLM response generation failed: {e}")
        # Graceful degradation — return search summary without LLM
        if results:
            source = results[0].source.split('/')[-1]
            response = (
                f"I found {len(results)} relevant memories. "
                f"The most relevant is from {source}: "
                f"{results[0].content[:150]}"
            )
        else:
            response = f"I searched the Codex for '{req.text}' but didn't find anything relevant."

    log.info(f"Voice response ({len(response)} chars): '{response[:80]}...'")

    return VoiceQueryResponse(
        query=req.text,
        response=response,
        sources_used=len(results),
        surface_count=len(surface_events),
    )
