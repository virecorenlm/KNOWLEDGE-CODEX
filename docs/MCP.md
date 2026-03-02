# Knowledge-Codex MCP Integration

How to give Claude (Vire) live read/write access to the Codex.

---

## What the MCP server does

Once connected, Claude can:

| Tool | What it does |
|------|-------------|
| `query_memory` | Semantic search across everything you've ingested |
| `write_memory` | Store observations, notes, summaries persistently |
| `surface_connections` | Find hidden connections between past and present thoughts |
| `list_memory` | Browse stored items by type or chronologically |
| `codex_status` | Check health of all services + memory count |

Memories written by `write_memory` are tagged `vire` so you can always
filter for what the AI has contributed vs what you ingested.

---

## Setup — Option A: Claude Desktop (local Python)

This is the recommended approach for running on your own machine.

### 1. Install dependencies

```bash
cd Knowledge-Codex/mcp
pip install -r requirements.txt
```

### 2. Start the Codex backend

```bash
# From the project root
docker-compose up backend qdrant postgres ollama -d

# Pull models if you haven't yet
bash scripts/pull-models.sh
```

### 3. Configure Claude Desktop

Find your Claude Desktop config file:

- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`
- **Linux**: `~/.config/Claude/claude_desktop_config.json`

Add this to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "knowledge-codex": {
      "command": "python",
      "args": ["-m", "mcp.main"],
      "cwd": "/absolute/path/to/Knowledge-Codex",
      "env": {
        "BACKEND_URL": "http://localhost:8100",
        "LOG_LEVEL": "INFO",
        "LOG_FILE": "/tmp/codex-mcp.log"
      }
    }
  }
}
```

Replace `/absolute/path/to/Knowledge-Codex` with the real path on your machine.

### 4. Restart Claude Desktop

The MCP server will appear in the tools panel.
You'll see the ⚡ icon indicating tools are available.

---

## Setup — Option B: Docker (MCP profile)

For running everything containerized.

```bash
docker-compose --profile mcp up
```

The MCP container runs the server and connects to the backend internally.

To connect Claude Desktop to a containerized MCP server, use a TCP tunnel:

```json
{
  "mcpServers": {
    "knowledge-codex": {
      "command": "python",
      "args": ["-m", "mcp.main"],
      "cwd": "/path/to/Knowledge-Codex",
      "env": {
        "BACKEND_URL": "http://localhost:8100"
      }
    }
  }
}
```

---

## Setup — Option C: Pi 5 (remote)

If the Codex is running on your Pi 5 and Claude Desktop is on another machine,
expose the backend port via SSH tunnel:

```bash
# On your local machine — forward Pi's backend to localhost
ssh -L 8100:localhost:8100 user@pi5.local -N
```

Then use `BACKEND_URL=http://localhost:8100` in the Claude Desktop config.
The MCP process runs locally but the Codex brain is on the Pi.

---

## Tools Reference

### `query_memory`

Semantic search. Returns ranked results + surfaced hidden connections.

```
What were you working on with Docker networking last month?
→ query_memory(query="docker networking", top_k=8)
```

### `write_memory`

Persist new knowledge into the Codex.

```
Store this as a memory: [summary of current conversation]
→ write_memory(text="...", source="vire-session", source_type="conversation", tags=["docker","networking"])
```

### `surface_connections`

Find forgotten threads relating to a topic.

```
Have I thought about this authentication problem before?
→ surface_connections(concept="JWT authentication token expiry", top_k=5)
```

### `list_memory`

Browse what's been stored.

```
Show me everything ingested from terminal logs
→ list_memory(source_type="terminal", limit=20)
```

### `codex_status`

Check system health.

```
Is the Codex running?
→ codex_status()
```

---

## Restricting tool access

To limit which tools are available, set `ALLOWED_OPS` in the env:

```json
"env": {
  "ALLOWED_OPS": "query_memory,surface_connections,codex_status"
}
```

This is useful if you want read-only access (no `write_memory`).

---

## Logs

MCP protocol uses stdio — all logging goes to stderr or `LOG_FILE`.

```bash
# Watch MCP logs
tail -f /tmp/codex-mcp.log
```

---

## Troubleshooting

**Tools not appearing in Claude Desktop**
→ Check the `cwd` path is absolute and correct
→ Verify `python` is in PATH (`which python`)
→ Check logs: `tail -f /tmp/codex-mcp.log`

**`Cannot reach Codex backend`**
→ Make sure `docker-compose up backend qdrant postgres ollama` is running
→ Verify `http://localhost:8100/health` returns 200

**`Tool error: Embedding failed`**
→ Ollama is up but no embedding model is loaded
→ Run: `docker exec codex-ollama ollama pull nomic-embed-text`
