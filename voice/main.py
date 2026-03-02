"""
Knowledge-Codex — Voice Service Entry Point

Starts the full voice pipeline:
  OpenWakeWord → Whisper STT → Backend RAG → Piper TTS

Environment variables:
  BACKEND_URL     - Codex backend (default: http://backend:8100)
  WAKE_PHRASE     - wake word phrase (default: hey_codex)
  WAKE_THRESHOLD  - detection threshold 0-1 (default: 0.5)
  WHISPER_MODEL   - model size (default: base.en)
  PIPER_VOICE     - voice name (default: en_US-lessac-medium)
  LANGUAGE        - speech language (default: en)
  LOG_LEVEL       - DEBUG/INFO/WARNING (default: INFO)
"""
from __future__ import annotations
import asyncio
import logging
import os
import signal
import sys

# ── Logging ──────────────────────────────────────────────────────────
logging.basicConfig(
    level=getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S",
    stream=sys.stdout,
)
log = logging.getLogger("codex.voice")


async def main():
    from voice.pipeline import VoicePipeline

    pipeline = VoicePipeline(
        backend_url    = os.getenv("BACKEND_URL",    "http://backend:8100"),
        wake_phrase    = os.getenv("WAKE_PHRASE",    "hey_codex"),
        wake_threshold = float(os.getenv("WAKE_THRESHOLD", "0.5")),
        whisper_model  = os.getenv("WHISPER_MODEL",  "base.en"),
        piper_voice    = os.getenv("PIPER_VOICE",    "en_US-lessac-medium"),
        language       = os.getenv("LANGUAGE",       "en"),
    )

    loop = asyncio.get_event_loop()

    def _shutdown():
        log.info("Shutdown signal received")
        pipeline.stop()

    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, _shutdown)

    await pipeline.run()


if __name__ == "__main__":
    asyncio.run(main())
