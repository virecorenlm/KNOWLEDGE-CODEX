# Knowledge-Codex Voice Layer

Wake word → Speech recognition → RAG query → Spoken response.

No cloud. Fully local. Runs on Pi 5.

---

## Architecture

```
┌──────────────────────────────────────────────────────────┐
│                    VOICE PIPELINE                        │
│                                                          │
│  [mic]                                                   │
│    │                                                     │
│    ▼                                                     │
│  OpenWakeWord  ──── "hey codex" ────► wake event         │
│                                           │              │
│                                           ▼              │
│                                    AudioRecorder         │
│                                    (VAD-gated)           │
│                                           │              │
│                                           ▼              │
│                                    faster-whisper        │
│                                    (STT, base.en)        │
│                                           │              │
│                                           ▼              │
│                                    VoicePipeline         │
│                                    intent detect         │
│                                    ┌──────┴──────┐       │
│                                    ▼             ▼       │
│                              query_mode    note_mode     │
│                                    │             │       │
│                                    ▼             ▼       │
│                              /api/voice/   /api/ingest   │
│                               query                      │
│                              (Qdrant+LLM)                │
│                                    │                     │
│                                    ▼                     │
│                              Piper TTS                   │
│                              (en_US-lessac)              │
│                                    │                     │
│                                    ▼                     │
│                              [speakers]                  │
└──────────────────────────────────────────────────────────┘
```

---

## Quickstart

### 1. Run setup script

```bash
bash scripts/setup-voice.sh
```

This installs:
- Piper binary (auto-detects architecture — works on Pi 5)
- Default voice: `en_US-lessac-medium`
- Python deps: faster-whisper, openwakeword, pyaudio
- Pre-downloads Whisper `base.en` model

### 2. Start voice stack

```bash
# Start Codex + voice pipeline
docker-compose --profile voice up

# Or run directly (after setup)
python -m voice.main
```

### 3. Say the wake word

```
"Hey Codex"
```

Wait for the double-beep, then ask your question.

---

## Usage

### Query the Codex

```
"Hey Codex... what was I working on with Docker networking?"
"Hey Codex... do I have any notes about the Pi 5 setup?"
"Hey Codex... what did I learn about Qdrant last month?"
```

The pipeline retrieves relevant memories and generates a spoken response
grounded in your actual stored content.

### Store a voice note

Start with a trigger phrase:

```
"Hey Codex... note that the Piper voice quality is excellent on Pi 5"
"Hey Codex... remember that the embedding model needs 4GB RAM"
"Hey Codex... save: meeting with team decided to use LanceDB"
```

Trigger phrases: `note`, `remember`, `save`, `store`, `log`, `make a note`, `take a note`

---

## Configuration

In `config/codex.example.yaml`:

```yaml
voice:
  enabled: true
  whisper:
    model: "base.en"       # tiny.en / base.en / small.en / medium.en
    language: "en"
  piper:
    voice: "en_US-lessac-medium"
  wake_word: "hey codex"
```

Via environment variables:

```bash
WAKE_PHRASE=hey_codex       # underscore = space in wake word
WAKE_THRESHOLD=0.5          # 0.0-1.0, lower = more sensitive
WHISPER_MODEL=base.en       # model size
PIPER_VOICE=en_US-lessac-medium
LANGUAGE=en
```

---

## Voice Models

### Whisper Models (STT)

| Model | Size | Speed on Pi 5 | Quality |
|-------|------|---------------|---------|
| tiny.en | 40MB | ~1s | OK for clear speech |
| **base.en** | 150MB | ~2-3s | ← **recommended** |
| small.en | 500MB | ~5-8s | Better accuracy |
| medium.en | 1.5GB | ~15s | High accuracy |

### Piper Voices (TTS)

Download any voice:

```bash
PIPER_VOICES_DIR=./voice/piper/voices python -m voice.piper.download en_GB-alan-medium
```

Recommended voices:

| Voice | Description |
|-------|-------------|
| `en_US-lessac-medium` | American English, clear, natural ← default |
| `en_US-amy-medium` | American English, warm |
| `en_US-ryan-medium` | American English, natural male |
| `en_GB-alan-medium` | British English |
| `en_US-kristin-medium` | Professional American |

### Wake Word Models

Default: uses OpenWakeWord built-in models (closest available to "hey codex").

For a custom "hey codex" model:
1. Record ~200 samples of yourself saying "hey codex"
2. Train with OpenWakeWord training guide
3. Place `.onnx` file at `voice/models/hey_codex.onnx`
4. The detector auto-detects it on startup

---

## Pi 5 Deployment

The voice stack is designed to run on a 16GB Pi 5.

Memory budget with `base.en` Whisper:
- Whisper base.en: ~200MB
- OpenWakeWord: ~50MB
- Piper + voice model: ~150MB
- Voice pipeline: ~50MB
- **Total voice: ~450MB**

Full stack memory budget on Pi 5:
- Ollama + mistral 7B (Q4): ~5GB
- Qdrant: ~200MB
- PostgreSQL: ~200MB
- Backend + ingest + voice: ~700MB
- **Total: ~6GB** — well within 16GB headroom

For best Pi 5 performance:
```yaml
whisper:
  model: "base.en"   # not small or medium
ollama:
  models:
    default: "phi3"  # 3.8B, fast on Pi 5
    embedding: "nomic-embed-text"
```

---

## Troubleshooting

**No audio input detected**
```bash
# List audio devices
python -c "import pyaudio; p = pyaudio.PyAudio(); [print(p.get_device_info_by_index(i)) for i in range(p.get_device_count())]"
```

**Wake word too sensitive / not sensitive enough**
```bash
# Lower threshold = more sensitive (more false positives)
# Higher threshold = less sensitive (may miss wake word)
WAKE_THRESHOLD=0.3  # more sensitive
WAKE_THRESHOLD=0.7  # less sensitive
```

**Docker audio passthrough**
```yaml
# In docker-compose.yaml, voice service needs:
devices:
  - /dev/snd:/dev/snd
```

**Piper not found**
```bash
bash scripts/setup-voice.sh
```

**Whisper slow on first run**
First transcription downloads the model (~150MB for base.en). Subsequent calls are fast.
Pre-download: `python -m faster_whisper.utils download base.en`
