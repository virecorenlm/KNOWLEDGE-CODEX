"""
Parsers — extract clean text from supported file types.
Each parser returns a plain string. Errors are raised to the caller.
"""
from __future__ import annotations
import logging
from pathlib import Path

log = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx", ".jsonl"}


def detect_type(path: Path) -> str:
    return path.suffix.lower().lstrip(".")


def parse_file(path: Path) -> str:
    """
    Dispatch to the right parser based on file extension.
    Returns extracted text as a string.
    Raises ValueError for unsupported types.
    Raises RuntimeError if extraction fails.
    """
    ftype = detect_type(path)

    parsers = {
        "txt":  _parse_txt,
        "md":   _parse_md,
        "pdf":  _parse_pdf,
        "docx": _parse_docx,
        "jsonl": _parse_jsonl,
    }

    if ftype not in parsers:
        raise ValueError(f"Unsupported file type: {path.suffix}")

    return parsers[ftype](path)


# ── Individual parsers ────────────────────────────────────────────────

def _parse_txt(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace").strip()


def _parse_md(path: Path) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")
    # Strip frontmatter if present (---...---)
    import re
    text = re.sub(r"^---\n.*?\n---\n", "", text, flags=re.DOTALL)
    return text.strip()


def _parse_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        raise RuntimeError("pypdf not installed. Run: pip install pypdf")

    reader = PdfReader(str(path))
    pages = []
    for i, page in enumerate(reader.pages):
        try:
            text = page.extract_text()
            if text:
                pages.append(text.strip())
        except Exception as e:
            log.warning(f"Could not extract page {i} from {path.name}: {e}")

    if not pages:
        raise RuntimeError(f"No text extracted from PDF: {path.name}")

    return "\n\n".join(pages)


def _parse_docx(path: Path) -> str:
    try:
        from docx import Document
    except ImportError:
        raise RuntimeError("python-docx not installed. Run: pip install python-docx")

    doc = Document(str(path))
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]

    if not paragraphs:
        raise RuntimeError(f"No text extracted from DOCX: {path.name}")

    return "\n\n".join(paragraphs)


def _parse_jsonl(path: Path) -> str:
    """
    Parse JSONL files — each line is a JSON object.
    Extracts 'text', 'content', or 'message' fields if present,
    otherwise dumps the whole line as a string.
    """
    import json
    lines = []

    with open(path, encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                # Try common text field names
                text = (
                    obj.get("text")
                    or obj.get("content")
                    or obj.get("message")
                    or obj.get("body")
                    or str(obj)
                )
                lines.append(str(text).strip())
            except json.JSONDecodeError:
                lines.append(line)  # raw line fallback

    if not lines:
        raise RuntimeError(f"No content extracted from JSONL: {path.name}")

    return "\n".join(lines)
