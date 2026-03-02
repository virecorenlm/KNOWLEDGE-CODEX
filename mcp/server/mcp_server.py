"""
Knowledge-Codex MCP Server

Implements the Model Context Protocol over stdio (JSON-RPC 2.0).
This is how Claude Desktop connects to local tools.

Transport: stdio (stdin/stdout)
Protocol:  MCP 2024-11-05

On startup:
  1. Connect to backend, wait until ready
  2. Read JSON-RPC messages from stdin
  3. Dispatch to tools
  4. Write responses to stdout

Claude sends:  initialize → tools/list → tools/call (repeatedly)
We respond:    capabilities → tool list → tool results
"""
from __future__ import annotations
import asyncio
import json
import logging
import os
import sys
from typing import Any

from mcp.server.codex_client import CodexClient
from mcp.server.tools import TOOLS

log = logging.getLogger(__name__)

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {
    "name": "knowledge-codex",
    "version": "0.1.0",
}


class MCPServer:
    def __init__(self, client: CodexClient, allowed_ops: list[str] = None):
        self.client = client
        # Filter to allowed operations if specified
        if allowed_ops:
            self.tools = {k: v for k, v in TOOLS.items() if k in allowed_ops}
        else:
            self.tools = TOOLS
        self._request_id = 0

    # ── I/O ─────────────────────────────────────────────────────────

    async def read_message(self) -> dict | None:
        """Read one JSON-RPC message from stdin."""
        loop = asyncio.get_event_loop()
        try:
            line = await loop.run_in_executor(None, sys.stdin.readline)
            if not line:
                return None
            return json.loads(line.strip())
        except (json.JSONDecodeError, EOFError):
            return None

    def write_message(self, msg: dict):
        """Write one JSON-RPC message to stdout."""
        sys.stdout.write(json.dumps(msg) + '\n')
        sys.stdout.flush()

    def respond(self, request_id: Any, result: Any):
        self.write_message({
            "jsonrpc": "2.0",
            "id": request_id,
            "result": result,
        })

    def error(self, request_id: Any, code: int, message: str):
        self.write_message({
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": code, "message": message},
        })

    # ── Handlers ────────────────────────────────────────────────────

    def handle_initialize(self, req_id: Any, params: dict):
        self.respond(req_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "serverInfo": SERVER_INFO,
            "capabilities": {
                "tools": {},
            },
        })
        log.info(f"MCP initialized — client: {params.get('clientInfo', {}).get('name', 'unknown')}")

    def handle_tools_list(self, req_id: Any):
        tools_out = []
        for name, tool in self.tools.items():
            tools_out.append({
                "name": name,
                "description": tool["description"],
                "inputSchema": tool["inputSchema"],
            })
        self.respond(req_id, {"tools": tools_out})
        log.info(f"Tool list sent: {list(self.tools.keys())}")

    async def handle_tools_call(self, req_id: Any, params: dict):
        tool_name = params.get("name", "")
        arguments = params.get("arguments", {})

        if tool_name not in self.tools:
            self.error(req_id, -32601, f"Unknown tool: {tool_name}")
            return

        log.info(f"Tool call: {tool_name}({json.dumps(arguments)[:120]})")

        try:
            fn = self.tools[tool_name]["fn"]
            result_text = await fn(self.client, arguments)
            self.respond(req_id, {
                "content": [
                    {"type": "text", "text": result_text}
                ],
                "isError": False,
            })
        except Exception as e:
            log.error(f"Tool {tool_name} failed: {e}")
            self.respond(req_id, {
                "content": [
                    {"type": "text", "text": f"Tool error: {e}"}
                ],
                "isError": True,
            })

    def handle_ping(self, req_id: Any):
        self.respond(req_id, {})

    # ── Main loop ───────────────────────────────────────────────────

    async def run(self):
        log.info("MCP server ready — listening on stdio")

        while True:
            msg = await self.read_message()
            if msg is None:
                log.info("stdin closed — shutting down")
                break

            method   = msg.get("method", "")
            req_id   = msg.get("id")
            params   = msg.get("params", {})

            try:
                if method == "initialize":
                    self.handle_initialize(req_id, params)

                elif method == "initialized":
                    pass  # notification — no response needed

                elif method == "tools/list":
                    self.handle_tools_list(req_id)

                elif method == "tools/call":
                    await self.handle_tools_call(req_id, params)

                elif method == "ping":
                    self.handle_ping(req_id)

                elif req_id is not None:
                    # Unknown method with an ID — send error
                    self.error(req_id, -32601, f"Method not found: {method}")

            except Exception as e:
                log.error(f"Unhandled error for {method}: {e}")
                if req_id is not None:
                    self.error(req_id, -32603, f"Internal error: {e}")
