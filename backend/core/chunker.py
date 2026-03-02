from __future__ import annotations
import re


def chunk_text(text: str, chunk_size: int = 512, overlap: int = 64) -> list[str]:
    """
    Split text into overlapping chunks by approximate token count.
    Uses word boundaries — no mid-word splits.
    """
    # Normalize whitespace
    text = re.sub(r"\n{3,}", "\n\n", text.strip())
    words = text.split()

    if not words:
        return []

    chunks = []
    start = 0

    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunk = " ".join(words[start:end])
        chunks.append(chunk)
        if end == len(words):
            break
        start += chunk_size - overlap

    return [c for c in chunks if c.strip()]


def smart_chunk(text: str, chunk_size: int = 512, overlap: int = 64) -> list[str]:
    """
    Chunk text while trying to respect paragraph/section boundaries.
    Prefers splitting at double newlines before falling back to word count.
    """
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]

    chunks = []
    current_words: list[str] = []

    for para in paragraphs:
        para_words = para.split()

        # If adding this paragraph would overflow, flush first
        if current_words and len(current_words) + len(para_words) > chunk_size:
            chunks.append(" ".join(current_words))
            # Keep overlap from end of previous chunk
            current_words = current_words[-overlap:] if overlap else []

        current_words.extend(para_words)

        # If single paragraph is too long, force-chunk it
        if len(current_words) >= chunk_size:
            forced = chunk_text(" ".join(current_words), chunk_size, overlap)
            chunks.extend(forced[:-1])
            # Keep last chunk as carry-over
            current_words = forced[-1].split() if forced else []

    if current_words:
        chunks.append(" ".join(current_words))

    return [c for c in chunks if c.strip()]
