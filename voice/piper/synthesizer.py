"""
Piper TTS Synthesizer

Converts text to speech using Piper — a fast, local, high-quality
neural TTS engine. Designed to run efficiently on CPU/Pi 5.

Piper voices: https://huggingface.co/rhasspy/piper-voices
Default: en_US-lessac-medium — clear, natural, American English

Audio output:
  - Synthesizes to WAV bytes
  - Plays via pyaudio directly (no temp files needed for playback)
  - Can also return raw bytes for streaming

Pi 5 performance: ~2-3x realtime on medium voices (fast enough)
"""
from __future__ import annotations
import io
import json
import logging
import os
import subprocess
import wave
from pathlib import Path
from typing import Optional

import numpy as np

log = logging.getLogger(__name__)

PIPER_BIN      = os.getenv("PIPER_BIN", "/usr/local/bin/piper")
VOICES_DIR     = Path(os.getenv("PIPER_VOICES_DIR", "/app/voices"))
DEFAULT_VOICE  = os.getenv("PIPER_VOICE", "en_US-lessac-medium")
SAMPLE_RATE    = 22050  # Piper default output rate


class PiperSynthesizer:
    """
    Synthesizes speech using Piper subprocess.
    Piper is a C++ binary — we call it via subprocess with stdin/stdout piping.
    """

    def __init__(
        self,
        voice: str = DEFAULT_VOICE,
        voices_dir: Path = VOICES_DIR,
        piper_bin: str = PIPER_BIN,
        speaking_rate: float = 1.0,
    ):
        self.voice        = voice
        self.voices_dir   = voices_dir
        self.piper_bin    = piper_bin
        self.speaking_rate = speaking_rate
        self._model_path  = None
        self._config_path = None

    def _resolve_voice(self) -> tuple[Path, Path]:
        """Find the .onnx model and .json config for the current voice."""
        # Try exact name first
        model = self.voices_dir / f"{self.voice}.onnx"
        config = self.voices_dir / f"{self.voice}.onnx.json"

        if model.exists() and config.exists():
            return model, config

        # Search recursively
        for m in self.voices_dir.rglob("*.onnx"):
            if self.voice in m.name:
                c = m.with_suffix(".onnx.json")
                if c.exists():
                    log.info(f"Found voice: {m}")
                    return m, c

        raise FileNotFoundError(
            f"Voice '{self.voice}' not found in {self.voices_dir}.\n"
            f"Download it: python -m piper.download --voices-dir {self.voices_dir} {self.voice}"
        )

    def synthesize(self, text: str) -> Optional[bytes]:
        """
        Synthesize text to WAV bytes.
        Returns raw WAV bytes or None on failure.
        """
        if not text.strip():
            return None

        try:
            model_path, config_path = self._resolve_voice()
        except FileNotFoundError as e:
            log.error(str(e))
            return None

        cmd = [
            self.piper_bin,
            "--model", str(model_path),
            "--config", str(config_path),
            "--output-raw",  # raw PCM to stdout
            "--sentence-silence", "0.3",
        ]

        if self.speaking_rate != 1.0:
            cmd += ["--length-scale", str(1.0 / self.speaking_rate)]

        try:
            result = subprocess.run(
                cmd,
                input=text.encode("utf-8"),
                capture_output=True,
                timeout=30,
            )

            if result.returncode != 0:
                log.error(f"Piper failed: {result.stderr.decode()}")
                return None

            raw_pcm = result.stdout
            if not raw_pcm:
                log.warning("Piper returned empty audio")
                return None

            # Wrap raw PCM in WAV container
            wav_bytes = _pcm_to_wav(raw_pcm, SAMPLE_RATE)
            log.info(f"Synthesized {len(text)} chars → {len(wav_bytes)} bytes WAV")
            return wav_bytes

        except subprocess.TimeoutExpired:
            log.error("Piper synthesis timed out")
            return None
        except FileNotFoundError:
            log.error(
                f"Piper binary not found at {self.piper_bin}.\n"
                "Install it: https://github.com/rhasspy/piper/releases"
            )
            return None
        except Exception as e:
            log.error(f"Piper synthesis failed: {e}")
            return None

    def play(self, wav_bytes: bytes):
        """Play WAV bytes directly through the default audio output."""
        try:
            import pyaudio
        except ImportError:
            log.error("pyaudio not installed — cannot play audio")
            return

        try:
            buf = io.BytesIO(wav_bytes)
            with wave.open(buf, 'rb') as wf:
                pa = pyaudio.PyAudio()
                stream = pa.open(
                    format=pa.get_format_from_width(wf.getsampwidth()),
                    channels=wf.getnchannels(),
                    rate=wf.getframerate(),
                    output=True,
                )
                chunk = 1024
                data = wf.readframes(chunk)
                while data:
                    stream.write(data)
                    data = wf.readframes(chunk)
                stream.stop_stream()
                stream.close()
                pa.terminate()
        except Exception as e:
            log.error(f"Audio playback failed: {e}")

    def speak(self, text: str):
        """Synthesize and immediately play. Convenience method."""
        log.info(f"Speaking: '{text[:60]}{'…' if len(text) > 60 else ''}'")
        wav = self.synthesize(text)
        if wav:
            self.play(wav)


def _pcm_to_wav(pcm: bytes, sample_rate: int) -> bytes:
    """Wrap raw int16 PCM in a WAV container."""
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)       # int16
        wf.setframerate(sample_rate)
        wf.writeframes(pcm)
    return buf.getvalue()
