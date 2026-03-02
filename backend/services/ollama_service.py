from __future__ import annotations
import logging
from typing import Optional

import httpx

from backend.core.config import CodexConfig

log = logging.getLogger(__name__)


class OllamaService:
    """
    Async HTTP client for Ollama.
    Handles embeddings and chat completions.
    """

    def __init__(self, cfg: CodexConfig):
        self.cfg = cfg
        self.base_url = cfg.ollama_url
        self.timeout = cfg.ollama_timeout

    async def embed(self, text: str) -> list[float]:
        """
        Generate an embedding vector for a text string.
        Uses nomic-embed-text by default.
        Returns a list of floats (768 dims for nomic-embed-text).
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(
                    f"{self.base_url}/api/embed",
                    json={
                        "model": self.cfg.ollama_embedding_model,
                        "input": text,
                    },
                )
                response.raise_for_status()
                data = response.json()
                # Ollama returns {"embeddings": [[...]]}
                embeddings = data.get("embeddings") or data.get("embedding")
                if isinstance(embeddings[0], list):
                    return embeddings[0]
                return embeddings
            except httpx.ConnectError:
                raise RuntimeError(
                    f"Cannot reach Ollama at {self.base_url}. "
                    "Is it running? Try: docker-compose up ollama"
                )
            except Exception as e:
                raise RuntimeError(f"Ollama embed failed: {e}")

    async def chat(
        self,
        prompt: str,
        system: Optional[str] = None,
        model: Optional[str] = None,
    ) -> str:
        """
        Single-turn chat completion.
        Returns the assistant's response as a string.
        """
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(
                    f"{self.base_url}/api/chat",
                    json={
                        "model": model or self.cfg.ollama_model,
                        "messages": messages,
                        "stream": False,
                    },
                )
                response.raise_for_status()
                data = response.json()
                return data["message"]["content"].strip()
            except httpx.ConnectError:
                raise RuntimeError(f"Cannot reach Ollama at {self.base_url}")
            except Exception as e:
                raise RuntimeError(f"Ollama chat failed: {e}")

    async def summarize(self, text: str) -> str:
        """Generate a concise summary of a text chunk."""
        return await self.chat(
            prompt=f"Summarize this in 2-3 sentences. Be direct and specific.\n\n{text[:3000]}",
            system="You are a precise knowledge summarizer. Output only the summary — no preamble.",
        )

    async def extract_tags(self, text: str) -> list[str]:
        """Extract 3-7 semantic tags from text."""
        result = await self.chat(
            prompt=f"Extract 3-7 semantic tags from this text. Output ONLY a comma-separated list of lowercase tags.\n\n{text[:2000]}",
            system="You are a semantic tagger. Output only comma-separated tags, nothing else.",
        )
        return [t.strip().lower() for t in result.split(",") if t.strip()]

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                return response.status_code == 200
        except Exception:
            return False

    async def list_models(self) -> list[str]:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                data = response.json()
                return [m["name"] for m in data.get("models", [])]
        except Exception:
            return []
