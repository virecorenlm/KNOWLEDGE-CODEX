"""
File hashing for deduplication.
Uses SHA256 — fast enough for our file sizes, collision-safe.
"""
from __future__ import annotations
import hashlib
from pathlib import Path


def hash_file(path: Path, chunk_bytes: int = 65536) -> str:
    """
    Compute SHA256 hash of a file.
    Reads in chunks to handle large files without loading into memory.
    Returns lowercase hex string.
    """
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(chunk_bytes):
            h.update(chunk)
    return h.hexdigest()


def hash_text(text: str) -> str:
    """Hash a string directly — for manually ingested text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
