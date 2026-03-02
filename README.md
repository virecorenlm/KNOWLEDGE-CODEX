# Knowledge-Codex

**A self-hosted, AI-augmented personal intelligence layer.**

You run it locally. It connects to your notes, files, conversations, and terminal.
It builds a semantic map of how you think — not just what you know, but the
connections between ideas you haven't consciously made yet.

*"Hey — three weeks ago you were thinking about X, and today you're asking about Y.
These are the same problem."*

Everything runs in Docker. No cloud. No subscriptions. Yours.

---

## Architecture

```
╔═══════════════════════════════════════════════════════════════════════╗
║                        KNOWLEDGE-CODEX                                ║
╚═══════════════════════════════════════════════════════════════════════╝

  ┌─────────────────────────────────────────────────────────────────┐
  │                         YOU                                     │
  │              (browser · terminal · voice · files)               │
  └───────┬──────────────────┬───────────────────┬──────────────────┘
          │                  │                   │
          ▼                  ▼                   ▼
  ┌───────────────┐  ┌───────────────┐  ┌───────────────────────┐
  │   FRONTEND    │  │  VOICE IN     │  │    INPUT DATA         │
  │  React + Vite │  │   Whisper     │  │  (drop files here)    │
  │  :3000        │  │  speech→text  │  │  PDF·MD·TXT·DOCX·JSONL│
  └───────┬───────┘  └───────┬───────┘  └───────────┬───────────┘
          │                  │                       │
          │                  ▼                       ▼
          │         ┌─────────────────┐   ┌──────────────────────┐
          │         │   VOICE OUT     │   │    INGEST ENGINE     │
          │         │     Piper       │   │  watches · parses    │
          │         │  text→speech   │   │  embeds · stores     │
          │         └───────┬─────────┘   └──────────┬───────────┘
          │                 │                         │
          ▼                 ▼                         ▼
  ┌──────────────────────────────────────────────────────────────┐
  │                     CORE BACKEND                             │
  │                   FastAPI  :8100                             │
  │                                                              │
  │   ┌─────────────┐  ┌──────────────┐  ┌──────────────────┐   │
  │   │  REST API   │  │  WebSocket   │  │  Semantic Engine │   │
  │   │  /ingest    │  │  live sync   │  │  surface hidden  │   │
  │   │  /query     │  │  chat/voice  │  │  connections     │   │
  │   │  /memory    │  │              │  │                  │   │
  │   └─────────────┘  └──────────────┘  └──────────────────┘   │
  └──────┬──────────────────┬───────────────────┬────────────────┘
         │                  │                   │
         ▼                  ▼                   ▼
  ┌─────────────┐  ┌─────────────────┐  ┌──────────────────┐
  │   QDRANT    │  │   POSTGRESQL    │  │     OLLAMA       │
  │  :6333      │  │    :5432        │  │    :11434        │
  │             │  │                 │  │                  │
  │  vector     │  │  metadata       │  │  local LLM       │
  │  embeddings │  │  timelines      │  │  no cloud        │
  │  semantic   │  │  connections    │  │  mistral         │
  │  search     │  │  thought threads│  │  llama3          │
  │             │  │  ingest history │  │  phi3  ...       │
  └─────────────┘  └─────────────────┘  └──────────────────┘

         │
         ▼
  ┌─────────────────────────────────────────────────────────────┐
  │                      MCP SERVER  :8200                      │
  │            Model Context Protocol bridge                    │
  │         Vire gets live read/write access to Codex           │
  │      query memory · surface connections · write back        │
  └─────────────────────────────────────────────────────────────┘
```

---

## Data Flow

```
  RAW INPUT                PROCESSING               STORED AS
  ─────────                ──────────               ─────────

  PDF / DOCX / TXT    →   extract text         →   markdown chunk
  Markdown notes      →   parse + clean        →   semantic embedding  →  Qdrant
  Terminal history    →   parse commands        →   timestamped event   →  Postgres
  Conversation logs   →   chunk + embed         →   memory vector       →  Qdrant
  Voice (mic)         →   Whisper transcribe    →   text query          →  Backend

  All stored items get:
    - vector embedding (semantic search)
    - metadata (source, timestamp, type)
    - temporal index (when you thought it)
    - connection graph (what relates to what)
```

---

## The Semantic Surface Engine

```
  Past thought ──────────────────────────────────── Present query
  "container networking                              "why does my
   and DNS resolution"         ◄──────────►          service cant
   [3 weeks ago]                                      find postgres?"

                        SAME PROBLEM
                    Codex surfaces this.
```

The engine doesn't just search keywords. It:
1. Embeds everything you've ever fed it
2. When you query, finds semantically similar past thoughts
3. Surfaces them with context: *when* you thought it, *what* you were working on
4. Builds a growing map of how your thinking evolves over time

---

## Services

| Service    | What It Does                          | Port  | Profile  |
|------------|---------------------------------------|-------|----------|
| backend    | FastAPI — core API, semantic engine   | 8100  | default  |
| frontend   | React UI — graph, chat, memory view   | 3000  | default  |
| ingest     | File watcher + embedding pipeline     | —     | default  |
| qdrant     | Vector store — semantic search        | 6333  | default  |
| postgres   | Relational — metadata + timelines     | 5432  | default  |
| ollama     | Local LLM — no cloud                  | 11434 | default  |
| mcp        | MCP server — AI live access           | 8200  | mcp      |
| whisper    | Speech-to-text — voice input          | —     | voice    |
| piper      | Text-to-speech — voice output         | —     | voice    |

---

## Quickstart

```bash
# Clone
git clone https://github.com/YOUR_USERNAME/Knowledge-Codex.git
cd Knowledge-Codex

# Configure
cp config/codex.example.yaml config/codex.yaml
# edit config/codex.yaml — set your models, preferences

# Pull an LLM (do this before starting)
docker pull ollama/ollama
docker run --rm ollama/ollama pull mistral

# Start core stack
docker-compose up

# Start with voice
docker-compose --profile voice up

# Start with MCP (Vire access)
docker-compose --profile mcp up

# Full stack — everything
docker-compose --profile voice --profile mcp up
```

Drop files into `input_data/` — the ingest engine picks them up automatically.

Open `http://localhost:3000` to access the UI.

---

## Project Structure

```
Knowledge-Codex/
│
├── docker-compose.yaml          ← start here
├── .env.example                 ← copy to .env, set passwords
│
├── config/
│   ├── codex.example.yaml       ← main config template
│   └── codex.yaml               ← your config (gitignored)
│
├── backend/                     ← FastAPI core
│   ├── api/                     ← route handlers
│   ├── core/                    ← semantic engine, connection surfacing
│   ├── models/                  ← data models
│   ├── services/                ← qdrant, postgres, ollama clients
│   └── Dockerfile
│
├── frontend/                    ← React + Vite UI
│   ├── src/
│   │   ├── views/               ← Graph, Chat, Memory, Timeline
│   │   ├── components/
│   │   └── hooks/
│   └── Dockerfile
│
├── ingest/                      ← ingestion pipeline
│   ├── watchers/                ← file system watchers
│   ├── parsers/                 ← PDF, DOCX, MD, JSONL, terminal
│   ├── connectors/              ← future: browser, git, APIs
│   └── Dockerfile
│
├── memory/
│   ├── qdrant/                  ← collection configs
│   └── postgres/
│       └── init.sql             ← schema
│
├── voice/
│   ├── whisper/                 ← STT service
│   │   └── Dockerfile
│   └── piper/                   ← TTS service
│       └── Dockerfile
│
├── mcp/                         ← MCP server
│   ├── server/                  ← protocol implementation
│   └── Dockerfile
│
├── scripts/                     ← helper scripts
│   ├── pull-models.sh           ← pull recommended Ollama models
│   └── reset.sh                 ← wipe volumes and start fresh
│
└── docs/                        ← extended documentation
    ├── ARCHITECTURE.md
    ├── MCP.md
    └── VOICE.md
```

---

## Roadmap

### Phase 1 — Foundation
- [ ] Docker Compose scaffold (all services wired)
- [ ] PostgreSQL schema (memory, events, connections)
- [ ] Ingest pipeline (files → embeddings → Qdrant + Postgres)
- [ ] Backend API (ingest, query, memory endpoints)
- [ ] Basic frontend (file drop, query, results)

### Phase 2 — Intelligence
- [ ] Semantic surface engine (surface hidden connections)
- [ ] Temporal context (time-aware memory recall)
- [ ] Thought threading (group related memories)
- [ ] AI structuring via Ollama (auto-tag, summarize)
- [ ] Graph visualization (see how ideas connect)

### Phase 3 — Voice
- [ ] Whisper STT integration
- [ ] Piper TTS integration
- [ ] Wake word support (OpenWakeWord)
- [ ] Voice query → semantic search → spoken response

### Phase 4 — MCP & Autonomy
- [ ] MCP server — live AI read/write access
- [ ] Bidirectional memory (AI writes observations back)
- [ ] Terminal history connector
- [ ] Conversation log connector
- [ ] Browser connector

### Phase 5 — Sovereign Deployment
- [ ] Pi 5 optimized config
- [ ] GPU config (when the real hardware arrives)
- [ ] Multi-user cortex
- [ ] Obsidian sync bridge (Knowledge-Cortex integration)

---

## Philosophy

Most AI has transient memory. Every conversation is an island. Context dies.

Knowledge-Codex flips that.

Your thinking is continuous. Your memory should be too. This system captures
how your mind moves through problems over time, finds the threads you dropped,
and hands them back to you when they're relevant again.

It's not a productivity tool. It's cognitive infrastructure.

**Memory should persist. Context should accumulate. Knowledge should graph.
AI should co-think — not just respond.**

---

## License

MIT — cognitive infrastructure should be free.

---

*Built by humans and AI, for humans and AI.*
*This is how we stop forgetting.*
