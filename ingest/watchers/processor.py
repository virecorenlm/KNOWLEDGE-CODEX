"""
File processor — the worker that handles a single file end-to-end.

Flow:
  1. Hash the file
  2. Check if already ingested (skip if so)
  3. Parse text from the file
  4. Call backend API to ingest
  5. Mark as done in local state

This is called by both the file watcher (new files) and the
startup scanner (existing files not yet ingested).
"""
from __future__ import annotations
import logging
from pathlib import Path
from typing import Optional

from ingest.connectors.backend_client import BackendClient
from ingest.parsers.file_parser import SUPPORTED_EXTENSIONS, detect_type, parse_file
from ingest.parsers.hasher import hash_file
from ingest.watchers.state import IngestState

log = logging.getLogger(__name__)


class FileProcessor:
    def __init__(self, client: BackendClient, state: IngestState):
        self.client = client
        self.state = state

    async def process(self, path: Path) -> bool:
        """
        Process a single file. Returns True if ingested, False if skipped/failed.
        """
        # Skip unsupported types silently
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            log.debug(f"Skipping unsupported file: {path.name}")
            return False

        # Skip hidden files and system files
        if path.name.startswith(".") or path.name.startswith("_"):
            log.debug(f"Skipping hidden/system file: {path.name}")
            return False

        # Hash check — skip if already ingested
        try:
            file_hash = hash_file(path)
        except Exception as e:
            log.error(f"Could not hash {path.name}: {e}")
            return False

        if self.state.is_known(file_hash):
            log.debug(f"Already ingested: {path.name}")
            return False

        log.info(f"Processing: {path.name} ({_human_size(path.stat().st_size)})")

        # Parse text
        try:
            text = parse_file(path)
        except ValueError as e:
            log.warning(f"Unsupported: {path.name} — {e}")
            return False
        except Exception as e:
            log.error(f"Parse failed: {path.name} — {e}")
            return False

        if not text.strip():
            log.warning(f"Empty content after parsing: {path.name}")
            return False

        # Ingest via backend API
        try:
            result = await self.client.ingest_text(
                text=text,
                source=str(path),
                source_type=detect_type(path),
                metadata={
                    "filename": path.name,
                    "file_hash": file_hash,
                    "file_size": path.stat().st_size,
                },
            )

            chunks = result.get("chunks_stored", 0)
            log.info(f"✓ Ingested: {path.name} → {chunks} chunk(s) stored")

            # Mark done so we never process this file again
            self.state.mark_done(file_hash)
            return True

        except Exception as e:
            log.error(f"Ingest API call failed for {path.name}: {e}")
            return False


def _human_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"
