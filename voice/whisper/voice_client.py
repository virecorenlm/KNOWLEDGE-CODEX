"""
Voice Backend Client

Sends transcribed text to the Codex backend for processing.
The backend queries Qdrant for context, then calls Ollama for
a response grounded in your actual stored memory.

Two modes:
  query  — semantic search + surface engine + LLM answer
  ingest — store what was said as a memory (voice notes)
"""
from __future__ import annotations
import logging
from typing import Optional

import httpx

log = logging.getLogger(__name__)


class VoiceBackendClient:
    def __init__(self, backend_url: str = "http://backend:8100", timeout: int = 60):
        self.base = backend_url.rstrip("/")
        self.timeout = timeout

    async def query_and_respond(self, text: str) -> str:
        """
        Send a voice query to the backend.
        Gets back a natural language response grounded in memory.

        Flow:
          text → /api/voice/query → Qdrant search → Ollama LLM → response text
        """
        async with httpx.AsyncClient(timeout=self.timeout) as c:
            try:
                r = await c.post(f"{self.base}/api/voice/query", json={"text": text})
                r.raise_for_status()
                return r.json().get("response", "I couldn't find an answer in the Codex.")
            except httpx.HTTPStatusError as e:
                log.error(f"Voice query failed: {e.response.status_code} {e.response.text}")
                return "There was a problem reaching the Codex."
            except Exception as e:
                log.error(f"Voice query error: {e}")
                return "I'm having trouble connecting to the Codex right now."

    async def ingest_voice_note(self, text: str) -> bool:
        """Store a voice note as memory."""
        async with httpx.AsyncClient(timeout=self.timeout) as c:
            try:
                r = await c.post(f"{self.base}/api/ingest", json={
                    "text": text,
                    "source": "voice-note",
                    "source_type": "conversation",
                    "tags": ["voice", "note"],
                    "metadata": {"input_method": "voice"},
                })
                r.raise_for_status()
                return True
            except Exception as e:
                log.error(f"Voice note ingest failed: {e}")
                return False

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=3) as c:
                r = await c.get(f"{self.base}/health")
                return r.status_code == 200
        except Exception:
            return False
