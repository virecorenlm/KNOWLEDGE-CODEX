"""
Local ingest state — tracks which files have been ingested.

The ingest container doesn't have direct Postgres access by design.
We keep a local JSON state file as a lightweight deduplication store.
If the backend confirms a successful ingest, we record the hash here.

On startup, we also check the backend's ingest log so state survives container restarts.
"""
from __future__ import annotations
import json
import logging
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

STATE_FILE = Path("/app/ingest_state.json")


class IngestState:
    """
    Persistent set of ingested file hashes.
    Backed by a JSON file on disk.
    """

    def __init__(self, state_file: Path = STATE_FILE):
        self.state_file = state_file
        self._hashes: set[str] = set()
        self._load()

    def _load(self):
        if self.state_file.exists():
            try:
                data = json.loads(self.state_file.read_text())
                self._hashes = set(data.get("ingested_hashes", []))
                log.info(f"Loaded ingest state: {len(self._hashes)} known files")
            except Exception as e:
                log.warning(f"Could not load ingest state: {e} — starting fresh")
                self._hashes = set()

    def _save(self):
        try:
            self.state_file.write_text(
                json.dumps({"ingested_hashes": list(self._hashes)}, indent=2)
            )
        except Exception as e:
            log.warning(f"Could not save ingest state: {e}")

    def is_known(self, file_hash: str) -> bool:
        return file_hash in self._hashes

    def mark_done(self, file_hash: str):
        self._hashes.add(file_hash)
        self._save()

    def forget(self, file_hash: str):
        """Remove hash — forces re-ingest on next scan."""
        self._hashes.discard(file_hash)
        self._save()

    def count(self) -> int:
        return len(self._hashes)
