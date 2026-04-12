# CLAUDE.md — Knowledge-Codex AI Assistant Guide

This file provides context for AI assistants (Claude, Copilot, etc.) working in this repository.

---

## Project Overview

**Knowledge-Codex** is a self-hosted, AI-augmented personal intelligence layer — a cognitive infrastructure system that builds a persistent, semantic memory of how you think over time. Unlike typical productivity tools, it captures connections between ideas and surfaces hidden relationships between past and present thoughts.

> "Memory should persist. Context should accumulate. Knowledge should graph."

**Current version**: 0.1.0 (Phase 1 — Foundation complete)

---

## Repository Structure

```
KNOWLEDGE-CODEX/
├── backend/              # FastAPI core API server
│   ├── main.py           # App entry point + lifespan management
│   ├── core/             # Business logic (surface engine, chunker, config)
│   ├── api/              # Route handlers (health, ingest, query, memory, voice)
│   ├── services/         # External service clients + DI (postgres, qdrant, ollama)
│   └── models/           # Pydantic schemas
├── frontend/             # React + Vite web UI
│   └── src/
│       ├── App.jsx        # Main shell + view routing
│       ├── api.js         # HTTP client wrapper
│       ├── hooks/         # Custom React hooks
│       └── views/         # QueryView, GraphView, MemoryView, IngestView
├── ingest/               # File watcher + parsing pipeline
│   ├── main.py           # Orchestration entry point
│   ├── watchers/         # Filesystem monitoring + processing + state
│   ├── parsers/          # PDF, DOCX, TXT, MD, JSONL parsers + SHA256 dedup
│   └── connectors/       # Backend API client
├── voice/                # Speech-to-text (Whisper) + text-to-speech (Piper)
│   ├── main.py           # VoicePipeline entry point
│   ├── pipeline.py       # Wake word → STT → Query → TTS
│   ├── whisper/          # Whisper STT container
│   └── piper/            # Piper TTS container
├── mcp/                  # Model Context Protocol server
│   ├── main.py           # MCP stdio server entry
│   └── server/           # Protocol implementation + backend client
├── memory/               # Database initialization
│   ├── postgres/init.sql  # Schema: memory_items, connections, surface_events, etc.
│   └── qdrant/           # Vector store configuration
├── config/               # Configuration templates
│   ├── codex.example.yaml              # Full Codex configuration template
│   └── claude_desktop_config.example.json  # Claude Desktop MCP integration
├── scripts/              # Helper scripts (pull-models.sh, reset.sh, setup-voice.sh)
├── docs/                 # Extended docs (MCP.md, VOICE.md)
├── docker-compose.yaml   # Full infrastructure definition
└── .env.example          # Environment variable template
```

---

## Architecture

Knowledge-Codex runs as a Docker Compose stack of microservices communicating over an internal bridge network (`codex-net`).

### Services

| Service    | Port  | Profile   | Purpose                             |
|------------|-------|-----------|-------------------------------------|
| `backend`  | 8100  | default   | FastAPI — ingest, query, surface    |
| `frontend` | 3000  | default   | React UI                            |
| `ingest`   | —     | default   | File watcher + parsing pipeline     |
| `qdrant`   | 6333  | default   | Vector store (semantic embeddings)  |
| `postgres` | 5432  | default   | Relational DB (metadata, graph)     |
| `ollama`   | 11434 | default   | Local LLM + embedding model server  |
| `mcp`      | 8200  | mcp       | MCP server for Claude Desktop       |
| `whisper`  | —     | voice     | Speech-to-text                      |
| `piper`    | —     | voice     | Text-to-speech                      |

### Data Flow

**Ingest path**: File drop → `ingest` watcher → parse (PDF/DOCX/TXT/MD/JSONL) → SHA256 dedup → POST `/api/ingest` → chunk → Ollama embed → Qdrant (vectors) + PostgreSQL (metadata)

**Query path**: User query → POST `/api/query` → Ollama embed → Qdrant semantic search → Surface Engine → ranked results + surfaced connections

**Voice path**: Mic → wake word detection → Whisper STT → text query → backend → Piper TTS → speaker

### The Surface Engine (`backend/core/surface_engine.py`)

The core differentiator. On every query it:
1. Runs semantic search across all ingested memory
2. Identifies results that are notably old or from different contexts
3. Surfaces hidden connections as `SurfaceEvent` messages — e.g., *"3 weeks ago you were thinking about the same problem"*

Tunable via `config/codex.yaml`:
- `similarity_threshold`: 0.78 (higher = stricter matching)
- `max_results`: 5 (connections surfaced per query)
- `time_weight`: 0.2 (recency influence on ranking)
- `lookback_days`: 90 (search window)

---

## Tech Stack

### Backend (Python)
- **FastAPI** 0.115.0 + **Uvicorn** 0.30.6
- **asyncpg** 0.29.0 — async PostgreSQL
- **qdrant-client** 1.11.3 — async vector store
- **httpx** 0.27.2 — Ollama HTTP client
- **Pydantic** 2.9.2 — request/response validation
- **PyYAML** + **python-dotenv** — configuration

### Frontend (JavaScript)
- **React** 18.3.1 + **Vite** 5.4.2
- **react-force-graph-2d** 1.25.5 — graph visualization
- **date-fns** 3.6.0 — date formatting
- TypeScript type definitions included

### Ingest (Python)
- **watchdog** 4.0.1 — filesystem monitoring
- **pypdf** 6.7.0, **python-docx** 1.2.0 — document parsing

### Voice (Python)
- **faster-whisper** 1.0.3 — STT (2-4x faster than openai-whisper on CPU)
- **openwakeword** 0.6.0 — wake word detection
- **pyaudio** 0.2.14 — audio I/O

### MCP
- Custom stdio-based implementation (no external MCP SDK)

---

## Database Schema (PostgreSQL)

Defined in `memory/postgres/init.sql`:

| Table            | Purpose                                                   |
|------------------|-----------------------------------------------------------|
| `memory_items`   | Every ingested chunk: content, summary, tags, qdrant_id  |
| `connections`    | Surfaced relationships between memory items (similarity, type) |
| `surface_events` | Log of when connections were surfaced + user feedback    |
| `timeline_events`| Timestamped events linked to memory items                |
| `ingest_log`     | File ingestion tracking with SHA256 hash + status         |

`memory_items.metadata` and `connections.connection_type` use JSONB/enum for flexibility.

---

## Configuration

### Required setup before first run

1. Copy `.env.example` → `.env`, set `POSTGRES_PASSWORD`
2. Copy `config/codex.example.yaml` → `config/codex.yaml`, customize settings
3. For MCP: copy `config/claude_desktop_config.example.json` into Claude Desktop config

### Key config values (`config/codex.yaml`)
- `ollama.model`: default LLM (e.g., `mistral`)
- `ollama.embedding_model`: embedding model (default: `nomic-embed-text`)
- `ingest.watch_folder`: folder monitored for new files
- `ingest.chunk_size` / `ingest.chunk_overlap`: text chunking parameters
- `surface_engine.*`: tuning for connection surfacing

### Environment variables
- `POSTGRES_PASSWORD` — required
- `OLLAMA_URL` — optional override for external Ollama instance

---

## API Reference

### `POST /api/ingest`
Ingest raw text. Chunks, embeds, and stores with AI summarization.
```json
{
  "text": "...",
  "source": "filename.txt",
  "source_type": "document",
  "tags": ["optional"],
  "metadata": {}
}
```

### `POST /api/query`
Semantic search with surface events.
```json
{
  "query": "...",
  "top_k": 5,
  "source_type": null,
  "min_score": 0.0
}
```

### `GET /health`
Returns status of all connected services (backend, Qdrant, PostgreSQL, Ollama).

---

## Development Workflows

### Start the stack
```bash
# Core services
docker-compose up

# With voice pipeline
docker-compose --profile voice up

# With MCP server
docker-compose --profile mcp up

# Everything
docker-compose --profile voice --profile mcp up
```

### Pull required Ollama models
```bash
./scripts/pull-models.sh
```

### Reset all data (destructive)
```bash
./scripts/reset.sh
```

### Frontend development
```bash
cd frontend
npm install
npm run dev      # Dev server at http://localhost:3000
npm run build    # Production build
```

### Backend development (outside Docker)
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8100
```

### Ingest service (outside Docker)
```bash
cd ingest
pip install -r requirements.txt
python main.py
```

---

## Code Conventions

### Python
- **Async-first**: all I/O operations use `async`/`await` (asyncpg, qdrant-client, httpx)
- **Naming**: `snake_case` for functions/variables, `PascalCase` for classes
- **Services as singletons**: managed via `backend/services/deps.py` dependency injection
- **Separation of concerns**: `api/` (routing) → `services/` (external clients) → `core/` (business logic)
- **Configuration**: `CodexConfig` in `backend/core/config.py` merges YAML + env vars; don't bypass it
- Logging uses Python's `logging` module with structured messages
- Module-level docstrings explain purpose in context of the wider system

### JavaScript/React
- React hooks for state and side effects
- Single `api.js` module as the HTTP abstraction — add new backend calls there
- View-based component organization under `src/views/`
- Use `useCodex.js` hook for health status and standard API calls

### Docker
- Use Docker Compose profiles for optional services (don't add optional services to `default` profile)
- Services communicate via service names on `codex-net` (e.g., `http://backend:8100`)
- Shared volumes for cross-service file access (`input_data`)
- All services should define health checks with `retries` for proper startup ordering

### Git
- Feature work on branches prefixed with `claude/` or `feature/`
- `.env` and `config/codex.yaml` are gitignored — never commit secrets or personal config
- `__pycache__/`, `node_modules/`, Docker volume data are gitignored

---

## Key Design Decisions (context for future changes)

1. **Dual storage (Qdrant + PostgreSQL)**: Qdrant handles vector similarity search; PostgreSQL handles the temporal graph, connections table, and queryable metadata. Don't collapse these — they serve different access patterns.

2. **Ollama local LLM**: No cloud API dependency by design. Users own their models and data. Don't introduce cloud LLM calls without making them opt-in.

3. **Custom MCP over stdio**: The `mcp/` server implements the protocol directly to avoid external SDK dependencies. Keep it minimal.

4. **SHA256 deduplication**: The ingest pipeline hashes files before sending to backend. This prevents re-embedding the same content. Don't bypass the `ingest_log` check.

5. **Chunking with overlap**: `backend/core/chunker.py` uses overlapping windows to preserve context across chunk boundaries. Modifying chunk size affects embedding quality.

6. **Profiles for optional services**: Voice and MCP are profile-gated so the core stack stays lightweight. Keep new optional services behind profiles.

---

## Current Development Status (as of v0.1.0)

| Component          | Status        |
|--------------------|---------------|
| FastAPI scaffold   | Complete      |
| React UI           | Complete      |
| PostgreSQL schema  | Complete      |
| Qdrant integration | Complete      |
| File ingest pipeline | Functional  |
| Surface engine     | Prototyped    |
| Voice (Whisper/Piper) | In progress |
| MCP server         | In progress   |
| Graph visualization | In progress  |

**Planned phases**: Phase 2 (temporal context + thought threading) → Phase 3 (voice) → Phase 4 (MCP autonomy) → Phase 5 (sovereign deployment on Pi 5)

---

## Sensitive Files — Never Commit

- `.env` — database passwords
- `config/codex.yaml` — personal configuration (gitignored by design)
- Any Ollama model weights
- Docker volume data directories
