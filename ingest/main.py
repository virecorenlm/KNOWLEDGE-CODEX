"""
Knowledge-Codex — Ingest Engine
Entry point for the ingest container.

Responsibilities:
  - Wait for backend to be ready
  - Scan input_data/ for existing unprocessed files
  - Watch input_data/ for new/modified files in real time
  - Parse, hash, deduplicate, and send to backend API
"""
from __future__ import annotations
import asyncio
import logging
import os
import signal
import sys

# ── Logging ──────────────────────────────────────────────────────────
log_level = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, log_level, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S",
    stream=sys.stdout,
)
log = logging.getLogger("codex.ingest")


async def main():
    from ingest.connectors.backend_client import BackendClient
    from ingest.watchers.processor import FileProcessor
    from ingest.watchers.state import IngestState
    from ingest.watchers.watcher import FileWatcher

    backend_url = os.getenv("BACKEND_URL", "http://backend:8100")
    watch_folder = os.getenv("WATCH_FOLDER", "/app/input_data")
    watch_mode = os.getenv("WATCH_MODE", "true").lower() == "true"

    log.info("━" * 50)
    log.info("  Knowledge-Codex — Ingest Engine")
    log.info(f"  Backend:     {backend_url}")
    log.info(f"  Watch folder: {watch_folder}")
    log.info(f"  Mode:         {'continuous watch' if watch_mode else 'one-shot'}")
    log.info("━" * 50)

    # Services
    client = BackendClient(backend_url=backend_url)
    state = IngestState()
    processor = FileProcessor(client=client, state=state)
    watcher = FileWatcher(
        watch_folder=watch_folder,
        processor=processor,
        watch_mode=watch_mode,
    )

    # Wait for backend to be ready before doing anything
    await client.wait_for_backend(retries=30, delay=2.0)

    # Graceful shutdown on SIGTERM / SIGINT
    loop = asyncio.get_event_loop()

    def _shutdown():
        log.info("Shutting down ingest engine...")
        watcher.stop()
        loop.stop()

    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, _shutdown)

    log.info(f"State: {state.count()} file(s) previously ingested")

    # Run
    await watcher.run()


if __name__ == "__main__":
    asyncio.run(main())
