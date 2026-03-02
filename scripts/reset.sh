#!/bin/bash
# ─────────────────────────────────────────────
# Knowledge-Codex — Reset
# Wipes all volumes and starts fresh.
# WARNING: This deletes all your stored memory.
# ─────────────────────────────────────────────

echo "⚠️  WARNING: This will wipe all Codex memory and data."
read -p "Are you sure? Type 'yes' to continue: " confirm

if [ "$confirm" != "yes" ]; then
    echo "Cancelled."
    exit 0
fi

echo "Stopping containers..."
docker-compose down

echo "Removing volumes..."
docker volume rm knowledge-codex_qdrant_data 2>/dev/null || true
docker volume rm knowledge-codex_postgres_data 2>/dev/null || true

echo "Rebuilding..."
docker-compose up --build -d

echo "✓ Reset complete. Codex is fresh."
