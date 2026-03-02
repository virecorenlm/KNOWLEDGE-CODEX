"""
Knowledge-Codex MCP Server — Entry Point

Runs the MCP server over stdio so Claude Desktop can connect.

Usage (directly):
  python -m mcp.main

Usage (via Claude Desktop config):
  See docs/MCP.md for the claude_desktop_config.json setup.

Environment variables:
  BACKEND_URL    - Codex backend URL (default: http://localhost:8100)
  ALLOWED_OPS    - comma-separated list of allowed tools (default: all)
  LOG_LEVEL      - DEBUG, INFO, WARNING (default: INFO)
  LOG_FILE       - path to log file (default: stderr)
                   NOTE: stdout is reserved for MCP protocol — always log to stderr or file
"""
from __future__ import annotations
import asyncio
import logging
import os
import sys


def setup_logging():
    """
    CRITICAL: MCP uses stdio for the protocol.
    Logging MUST go to stderr or a file — never stdout.
    """
    level = getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO)
    log_file = os.getenv("LOG_FILE")

    handler = logging.FileHandler(log_file) if log_file else logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s — %(message)s",
        datefmt="%H:%M:%S"
    ))

    root = logging.getLogger()
    root.setLevel(level)
    root.addHandler(handler)


async def main():
    setup_logging()
    log = logging.getLogger("codex.mcp")

    from mcp.server.codex_client import CodexClient
    from mcp.server.mcp_server import MCPServer

    backend_url  = os.getenv("BACKEND_URL", "http://localhost:8100")
    allowed_ops  = os.getenv("ALLOWED_OPS", "").split(",") if os.getenv("ALLOWED_OPS") else None

    log.info("━" * 50)
    log.info("  Knowledge-Codex MCP Server")
    log.info(f"  Backend: {backend_url}")
    log.info(f"  Tools:   {allowed_ops or 'all'}")
    log.info("━" * 50)

    client = CodexClient(backend_url=backend_url)

    # Wait for backend — but don't block stdio startup
    try:
        await client.wait_for_backend(retries=15, delay=2.0)
    except RuntimeError as e:
        log.warning(f"Backend not ready: {e} — continuing anyway, tools may fail")

    server = MCPServer(client=client, allowed_ops=allowed_ops)
    await server.run()


if __name__ == "__main__":
    asyncio.run(main())
