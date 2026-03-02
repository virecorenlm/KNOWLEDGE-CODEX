"""
MCP Tool definitions.

Each tool maps to a callable operation on the Codex.
Tools are registered with the MCP server and exposed to Claude.

Operations:
  - query_memory       : semantic search across all stored memory
  - write_memory       : write new observations, notes, context into the Codex
  - surface_connections: ask the surface engine to find hidden connections
  - list_memory        : browse stored items with optional type filter
  - codex_status       : check health of all services + memory count
"""
from __future__ import annotations
import json
import logging
from datetime import datetime, timezone
from typing import Any

from mcp.server.codex_client import CodexClient

log = logging.getLogger(__name__)


def _fmt_result(result: dict) -> str:
    """Format a single query result for readable MCP output."""
    score  = f"{result.get('score', 0) * 100:.0f}%"
    source = result.get('source', '').split('/')[-1] or result.get('source', '')
    stype  = result.get('source_type', '')
    tags   = ', '.join(result.get('tags', [])[:5]) or 'none'
    summary = result.get('summary') or ''
    content = result.get('content', '')[:300]
    age = ''
    if result.get('ingested_at'):
        try:
            dt = datetime.fromisoformat(result['ingested_at'].replace('Z', '+00:00'))
            delta = datetime.now(timezone.utc) - dt
            days = delta.days
            if days == 0:
                age = 'today'
            elif days == 1:
                age = 'yesterday'
            elif days < 7:
                age = f'{days}d ago'
            elif days < 30:
                age = f'{days // 7}w ago'
            else:
                age = f'{days // 30}mo ago'
        except Exception:
            pass

    lines = [f"[{score}] {source} ({stype}){f'  ·  {age}' if age else ''}"]
    if summary:
        lines.append(f"  Summary: {summary}")
    lines.append(f"  Content: {content}{'…' if len(result.get('content','')) > 300 else ''}")
    if tags != 'none':
        lines.append(f"  Tags: {tags}")
    return '\n'.join(lines)


def _fmt_surface(ev: dict) -> str:
    return (
        f"⚡ {ev.get('message', '')}\n"
        f"   Score: {ev.get('score', 0) * 100:.0f}%  ·  Source: {ev.get('source', '').split('/')[-1]}\n"
        f"   Snippet: {ev.get('content', '')[:200]}{'…' if len(ev.get('content','')) > 200 else ''}"
    )


async def tool_query_memory(client: CodexClient, arguments: dict) -> str:
    """
    Semantic search across all stored memory.
    Returns ranked results + any surfaced hidden connections.
    """
    query      = arguments.get("query", "").strip()
    top_k      = int(arguments.get("top_k", 8))
    source_type = arguments.get("source_type")
    min_score  = float(arguments.get("min_score", 0.0))

    if not query:
        return "Error: query cannot be empty"

    try:
        data = await client.query(query, top_k=top_k, source_type=source_type, min_score=min_score)
    except Exception as e:
        return f"Error querying Codex: {e}"

    results = data.get("results", [])
    surface = data.get("surface_events", [])
    total   = data.get("total", len(results))

    if not results:
        return f"No memories found matching: '{query}'\nTry broader terms or check that content has been ingested."

    out = [f"Query: '{query}'  ·  {total} result(s)"]
    out.append("─" * 60)

    # Surface events first — these are the gold
    if surface:
        out.append(f"\n🔗 {len(surface)} HIDDEN CONNECTION(S) SURFACED:")
        for ev in surface:
            out.append(_fmt_surface(ev))
        out.append("")

    out.append("RESULTS:")
    for i, r in enumerate(results, 1):
        out.append(f"\n{i}. {_fmt_result(r)}")

    return '\n'.join(out)


async def tool_write_memory(client: CodexClient, arguments: dict) -> str:
    """
    Write new content into the Codex.
    Use this to store observations, summaries, notes, or anything
    that should persist in the knowledge graph.
    """
    text        = arguments.get("text", "").strip()
    source      = arguments.get("source", "vire")
    source_type = arguments.get("source_type", "txt")
    tags        = arguments.get("tags", [])
    metadata    = arguments.get("metadata", {})

    if not text:
        return "Error: text cannot be empty"

    # Auto-tag with vire origin
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(',') if t.strip()]
    if "vire" not in tags:
        tags.append("vire")

    # Stamp metadata
    metadata["written_by"] = "vire"
    metadata["written_at"] = datetime.now(timezone.utc).isoformat()

    try:
        result = await client.ingest(
            text=text,
            source=source,
            source_type=source_type,
            tags=tags,
            metadata=metadata,
        )
    except Exception as e:
        return f"Error writing to Codex: {e}"

    chunks = result.get("chunks_stored", 0)
    mem_id = result.get("memory_id", "")

    return (
        f"✓ Written to Codex\n"
        f"  Memory ID:   {mem_id}\n"
        f"  Chunks stored: {chunks}\n"
        f"  Source: {source}  ·  Type: {source_type}\n"
        f"  Tags: {', '.join(tags)}"
    )


async def tool_surface_connections(client: CodexClient, arguments: dict) -> str:
    """
    Ask the surface engine to find hidden connections for a concept.
    More focused than query — specifically surfaces forgotten context.
    """
    concept = arguments.get("concept", "").strip()
    top_k   = int(arguments.get("top_k", 5))

    if not concept:
        return "Error: concept cannot be empty"

    try:
        data = await client.query(concept, top_k=top_k, min_score=0.6)
    except Exception as e:
        return f"Error: {e}"

    surface = data.get("surface_events", [])
    results = data.get("results", [])

    if not surface and not results:
        return f"No connections found for: '{concept}'"

    out = [f"Surface scan for: '{concept}'"]
    out.append("─" * 60)

    if surface:
        out.append(f"\n⚡ {len(surface)} SURFACED CONNECTION(S):")
        for ev in surface:
            out.append(f"\n{_fmt_surface(ev)}")
    else:
        out.append("\nNo aged connections surfaced (all memories are recent or score too low)")

    if results:
        out.append(f"\n\nTop {len(results)} semantically similar memories:")
        for r in results[:3]:
            source = r.get('source', '').split('/')[-1]
            score  = f"{r.get('score', 0) * 100:.0f}%"
            out.append(f"  · [{score}] {source}: {r.get('content','')[:120]}…")

    return '\n'.join(out)


async def tool_list_memory(client: CodexClient, arguments: dict) -> str:
    """
    Browse stored memory items. Optionally filter by source type.
    """
    source_type = arguments.get("source_type")
    limit       = int(arguments.get("limit", 20))
    offset      = int(arguments.get("offset", 0))

    try:
        items = await client.list_memory(source_type=source_type, limit=limit, offset=offset)
        total = await client.memory_count()
    except Exception as e:
        return f"Error listing memory: {e}"

    if not items:
        return "No memory items found" + (f" of type '{source_type}'" if source_type else "")

    filter_str = f" (type: {source_type})" if source_type else ""
    out = [f"Memory{filter_str}  ·  Showing {offset+1}–{offset+len(items)} of {total} total"]
    out.append("─" * 60)

    for item in items:
        source  = item.get('source', '').split('/')[-1] or item.get('source', '')
        stype   = item.get('source_type', '')
        preview = (item.get('content') or item.get('summary') or '')[:80]
        tags    = ', '.join(item.get('tags', [])[:3])
        age     = ''
        if item.get('ingested_at'):
            try:
                dt = datetime.fromisoformat(item['ingested_at'].replace('Z', '+00:00'))
                delta = datetime.now(timezone.utc) - dt
                days = delta.days
                age = f"{days}d ago" if days > 0 else "today"
            except Exception:
                pass

        line = f"  [{stype}] {source}"
        if age:
            line += f"  ·  {age}"
        if tags:
            line += f"  ·  {tags}"
        line += f"\n         {preview}{'…' if len(preview) == 80 else ''}"
        out.append(line)

    return '\n'.join(out)


async def tool_codex_status(client: CodexClient, arguments: dict) -> str:
    """
    Check the health of all Codex services and memory count.
    """
    try:
        health = await client.health()
        count  = await client.memory_count()
    except Exception as e:
        return f"Cannot reach Codex backend: {e}"

    status   = health.get("status", "unknown")
    version  = health.get("version", "?")
    services = health.get("services", [])

    out = [f"Knowledge-Codex v{version}  ·  Status: {status.upper()}"]
    out.append(f"Total memories: {count:,}")
    out.append("─" * 40)
    out.append("Services:")
    for s in services:
        icon = "✓" if s.get("status") == "ok" else "✗"
        detail = f"  ({s.get('detail', '')})" if s.get("detail") else ""
        out.append(f"  {icon} {s.get('name', '?'):12} {s.get('status', '?')}{detail}")

    return '\n'.join(out)


# ── Tool registry ────────────────────────────────────────────────────

TOOLS = {
    "query_memory": {
        "fn": tool_query_memory,
        "description": (
            "Semantic search across all stored memory in the Knowledge-Codex. "
            "Returns ranked results with scores, summaries, and tags. "
            "Also surfaces hidden connections — memories from the past that relate "
            "to what you're asking about now. Use this to recall anything previously "
            "ingested: notes, documents, terminal history, conversations."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "What to search for. Natural language. Be specific."
                },
                "top_k": {
                    "type": "integer",
                    "description": "Number of results to return (default 8, max 20)",
                    "default": 8
                },
                "source_type": {
                    "type": "string",
                    "description": "Filter by source type: pdf, md, txt, docx, terminal, conversation, manual",
                    "enum": ["pdf", "md", "txt", "docx", "terminal", "conversation", "manual", "jsonl"]
                },
                "min_score": {
                    "type": "number",
                    "description": "Minimum similarity score 0.0–1.0 (default 0.0 = return all)",
                    "default": 0.0
                }
            },
            "required": ["query"]
        }
    },

    "write_memory": {
        "fn": tool_write_memory,
        "description": (
            "Write new content into the Knowledge-Codex. "
            "Use this to store observations, summaries, insights, action items, "
            "or anything worth remembering. Content is chunked, embedded, and stored "
            "as persistent memory that can be retrieved semantically. "
            "Written memories are tagged with 'vire' so they can be filtered later."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {
                    "type": "string",
                    "description": "The content to store. Can be notes, observations, summaries, code, anything."
                },
                "source": {
                    "type": "string",
                    "description": "Label for this memory's origin (default: 'vire')",
                    "default": "vire"
                },
                "source_type": {
                    "type": "string",
                    "description": "Type of content being stored",
                    "enum": ["txt", "md", "conversation", "terminal", "manual"],
                    "default": "txt"
                },
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Tags to attach for filtering (vire is added automatically)"
                },
                "metadata": {
                    "type": "object",
                    "description": "Any additional key-value metadata"
                }
            },
            "required": ["text"]
        }
    },

    "surface_connections": {
        "fn": tool_surface_connections,
        "description": (
            "Ask the surface engine to find hidden connections for a concept or topic. "
            "This is different from query_memory — it specifically looks for forgotten "
            "context: things ingested days or weeks ago that relate to what you're "
            "working on now. Use this when you want to know if you've thought about "
            "something before, or to find related threads across time."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "concept": {
                    "type": "string",
                    "description": "The concept, problem, or topic to surface connections for"
                },
                "top_k": {
                    "type": "integer",
                    "description": "How many connections to surface (default 5)",
                    "default": 5
                }
            },
            "required": ["concept"]
        }
    },

    "list_memory": {
        "fn": tool_list_memory,
        "description": (
            "Browse stored memory items chronologically. "
            "Use to get an overview of what's in the Codex, "
            "or filter by source type to see all PDFs, terminals, conversations, etc."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "source_type": {
                    "type": "string",
                    "description": "Filter by type: pdf, md, txt, docx, terminal, conversation, manual, jsonl"
                },
                "limit": {
                    "type": "integer",
                    "description": "Items to return (default 20, max 100)",
                    "default": 20
                },
                "offset": {
                    "type": "integer",
                    "description": "Pagination offset",
                    "default": 0
                }
            },
            "required": []
        }
    },

    "codex_status": {
        "fn": tool_codex_status,
        "description": (
            "Check the health and status of all Knowledge-Codex services. "
            "Returns status of Qdrant, PostgreSQL, and Ollama, "
            "plus total memory count. Use to verify the system is running."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
}
