#!/bin/bash
# ─────────────────────────────────────────────────────────────────
# Knowledge-Codex — Voice Setup Script
#
# Installs:
#   1. Piper TTS binary (from GitHub releases)
#   2. Default voice model (en_US-lessac-medium)
#   3. Python voice dependencies
#
# Usage:
#   bash scripts/setup-voice.sh
#   bash scripts/setup-voice.sh --voice en_GB-alan-medium
#
# Tested on: Ubuntu 22.04+, Raspberry Pi OS (aarch64), macOS
# ─────────────────────────────────────────────────────────────────
set -e

VOICE="${1:-en_US-lessac-medium}"
PIPER_VERSION="2023.11.14-2"
VOICES_DIR="./voice/piper/voices"
MODELS_DIR="./voice/models"

echo "╔══════════════════════════════════════════╗"
echo "║  Knowledge-Codex — Voice Setup           ║"
echo "╚══════════════════════════════════════════╝"
echo ""

# ── Detect architecture ──────────────────────────────────────────
ARCH=$(uname -m)
case "$ARCH" in
  x86_64)       PIPER_ARCH="amd64" ;;
  aarch64|arm64) PIPER_ARCH="arm64" ;;
  armv7l)       PIPER_ARCH="armv7" ;;
  *)
    echo "⚠ Unknown architecture: $ARCH"
    echo "  Download Piper manually: https://github.com/rhasspy/piper/releases"
    PIPER_ARCH=""
    ;;
esac

# ── Install Piper binary ─────────────────────────────────────────
if command -v piper &>/dev/null; then
  echo "✓ Piper already installed: $(which piper)"
elif [ -n "$PIPER_ARCH" ]; then
  echo "📦 Installing Piper ($PIPER_ARCH)..."
  PIPER_URL="https://github.com/rhasspy/piper/releases/download/${PIPER_VERSION}/piper_${PIPER_ARCH}.tar.gz"
  TMP=$(mktemp -d)
  curl -L "$PIPER_URL" -o "$TMP/piper.tar.gz"
  tar -xzf "$TMP/piper.tar.gz" -C "$TMP"
  sudo mv "$TMP/piper" /usr/local/bin/piper
  sudo chmod +x /usr/local/bin/piper
  rm -rf "$TMP"
  echo "✓ Piper installed: $(piper --version 2>&1 | head -1)"
fi

# ── Install Python voice dependencies ───────────────────────────
echo ""
echo "📦 Installing Python voice dependencies..."
pip install -r voice/requirements.txt --break-system-packages 2>/dev/null \
  || pip install -r voice/requirements.txt
echo "✓ Python dependencies installed"

# ── Download OpenWakeWord models ─────────────────────────────────
echo ""
echo "📦 Downloading OpenWakeWord models..."
python -c "
import openwakeword
openwakeword.utils.download_models()
print('✓ OpenWakeWord models downloaded')
" || echo "⚠ OpenWakeWord model download failed — will use built-in models"

# ── Download Piper voice ─────────────────────────────────────────
echo ""
echo "📦 Downloading Piper voice: $VOICE"
mkdir -p "$VOICES_DIR" "$MODELS_DIR"

PIPER_VOICES_DIR="$VOICES_DIR" python -m voice.piper.download "$VOICE"

# ── Download Whisper model ───────────────────────────────────────
echo ""
echo "📦 Pre-downloading Whisper model (base.en)..."
python -c "
from faster_whisper import WhisperModel
print('Downloading base.en model...')
m = WhisperModel('base.en', device='cpu', compute_type='int8', download_root='./voice/models')
print('✓ Whisper base.en ready')
" || echo "⚠ Whisper pre-download failed — will download on first use"

echo ""
echo "╔══════════════════════════════════════════╗"
echo "║  Voice setup complete!                   ║"
echo "╚══════════════════════════════════════════╝"
echo ""
echo "To start the voice pipeline:"
echo "  docker-compose --profile voice up"
echo ""
echo "Or run directly:"
echo "  python -m voice.main"
echo ""
echo "Available voices:"
PIPER_VOICES_DIR="$VOICES_DIR" python -m voice.piper.download --list
