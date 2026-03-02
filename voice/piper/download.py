"""
Piper Voice Downloader

Downloads voice models from HuggingFace to the local voices directory.
Run this once at setup or add new voices on demand.

Usage:
  python -m voice.piper.download en_US-lessac-medium
  python -m voice.piper.download --list
"""
from __future__ import annotations
import argparse
import json
import logging
import os
from pathlib import Path
from urllib.request import urlretrieve

log = logging.getLogger(__name__)

VOICES_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0"
VOICES_DIR  = Path(os.getenv("PIPER_VOICES_DIR", "/app/voices"))

# Curated list of good voices for the Codex
RECOMMENDED_VOICES = {
    "en_US-lessac-medium":   "American English, natural, clear — default",
    "en_US-amy-medium":      "American English, warm female",
    "en_US-ryan-medium":     "American English, natural male",
    "en_GB-alan-medium":     "British English, distinguished",
    "en_US-kristin-medium":  "American English, professional",
}


def download_voice(voice_name: str, voices_dir: Path = VOICES_DIR) -> bool:
    """
    Download a Piper voice model (.onnx + .json) from HuggingFace.
    Returns True on success.
    """
    voices_dir.mkdir(parents=True, exist_ok=True)

    # Parse voice name: en_US-lessac-medium → en/en_US/en_US-lessac-medium
    parts   = voice_name.split("-")
    lang    = parts[0].split("_")[0]          # en
    lang_r  = parts[0]                         # en_US
    subdir  = f"{lang}/{lang_r}/{voice_name}"

    model_url  = f"{VOICES_BASE}/{subdir}/{voice_name}.onnx"
    config_url = f"{VOICES_BASE}/{subdir}/{voice_name}.onnx.json"

    model_path  = voices_dir / f"{voice_name}.onnx"
    config_path = voices_dir / f"{voice_name}.onnx.json"

    success = True

    for url, dest in [(model_url, model_path), (config_url, config_path)]:
        if dest.exists():
            log.info(f"Already exists: {dest.name}")
            continue
        log.info(f"Downloading: {url}")
        try:
            def progress(block, block_size, total):
                if total > 0:
                    pct = block * block_size / total * 100
                    print(f"\r  {dest.name}: {min(pct, 100):.0f}%", end='', flush=True)

            urlretrieve(url, str(dest), reporthook=progress)
            print()  # newline after progress
            log.info(f"✓ {dest.name}")
        except Exception as e:
            log.error(f"Failed to download {url}: {e}")
            success = False

    return success


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    parser = argparse.ArgumentParser(description="Download Piper TTS voices")
    parser.add_argument("voice", nargs="?", help="Voice name to download")
    parser.add_argument("--list", action="store_true", help="List recommended voices")
    parser.add_argument("--voices-dir", default=str(VOICES_DIR), help="Voices directory")
    args = parser.parse_args()

    voices_dir = Path(args.voices_dir)

    if args.list:
        print("\nRecommended voices for Knowledge-Codex:\n")
        for name, desc in RECOMMENDED_VOICES.items():
            print(f"  {name:<35} {desc}")
        print(f"\nDownload with: python -m voice.piper.download <voice_name>\n")
        return

    if not args.voice:
        # Default: download the recommended voice
        voice = "en_US-lessac-medium"
        print(f"No voice specified — downloading default: {voice}")
    else:
        voice = args.voice

    ok = download_voice(voice, voices_dir)
    if ok:
        print(f"\n✓ Voice '{voice}' ready in {voices_dir}")
    else:
        print(f"\n✗ Failed to download '{voice}'")
        exit(1)


if __name__ == "__main__":
    main()
