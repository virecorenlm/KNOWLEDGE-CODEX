#!/bin/bash
# ─────────────────────────────────────────────
# Knowledge-Codex — Pull Recommended Models
# Run this after docker-compose up to pull
# the models Codex needs from Ollama
# ─────────────────────────────────────────────

set -e

OLLAMA_CONTAINER="codex-ollama"

echo "╔════════════════════════════════════════╗"
echo "║  Knowledge-Codex — Pulling Models      ║"
echo "╚════════════════════════════════════════╝"
echo ""

# Wait for Ollama to be ready
echo "⏳ Waiting for Ollama to be ready..."
until docker exec $OLLAMA_CONTAINER ollama list &>/dev/null; do
    sleep 2
done
echo "✓ Ollama is ready"
echo ""

# LLM — general use + structuring
echo "📦 Pulling mistral (LLM)..."
docker exec $OLLAMA_CONTAINER ollama pull mistral
echo "✓ mistral ready"
echo ""

# Embedding model
echo "📦 Pulling nomic-embed-text (embeddings)..."
docker exec $OLLAMA_CONTAINER ollama pull nomic-embed-text
echo "✓ nomic-embed-text ready"
echo ""

echo "╔════════════════════════════════════════╗"
echo "║  All models pulled. Codex is ready.    ║"
echo "╚════════════════════════════════════════╝"
echo ""
echo "Optional: pull a larger LLM for better structuring:"
echo "  docker exec $OLLAMA_CONTAINER ollama pull llama3"
echo "  docker exec $OLLAMA_CONTAINER ollama pull phi3"
