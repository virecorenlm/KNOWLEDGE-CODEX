"""
Whisper Transcriber

Converts recorded audio bytes to text using faster-whisper.
faster-whisper is a CTranslate2-based reimplementation — significantly
faster than openai-whisper on CPU, critical for Pi 5 deployment.

Models (size vs speed tradeoff):
  tiny.en   — fastest, good for clear speech, ~40MB
  base.en   — good balance, ~150MB  ← default
  small.en  — better accuracy, ~500MB
  medium.en — high accuracy, ~1.5GB (Pi 5 limit)
  large-v3  — best, ~3GB (use when real hardware arrives)
"""
from __future__ import annotations
import io
import logging
import os
import tempfile
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)


class WhisperTranscriber:
    """
    Transcribes WAV audio bytes to text using faster-whisper.
    Model is loaded once and reused.
    """

    def __init__(
        self,
        model_size: str = "base.en",
        device: str = "cpu",
        compute_type: str = "int8",         # int8 is fastest on CPU
        model_dir: str = "/app/models",
    ):
        self.model_size   = model_size
        self.device       = device
        self.compute_type = compute_type
        self.model_dir    = model_dir
        self._model       = None

    def _load(self):
        """Lazy load — only when first transcription is requested."""
        if self._model is not None:
            return
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            raise RuntimeError(
                "faster-whisper not installed. Run: pip install faster-whisper"
            )

        log.info(f"Loading Whisper model: {self.model_size} ({self.device}/{self.compute_type})")
        self._model = WhisperModel(
            self.model_size,
            device=self.device,
            compute_type=self.compute_type,
            download_root=self.model_dir,
        )
        log.info("✓ Whisper model loaded")

    def transcribe(self, audio_bytes: bytes, language: str = "en") -> Optional[str]:
        """
        Transcribe WAV audio bytes to text.
        Returns the transcribed string, or None if nothing detected.
        """
        self._load()

        # Write to temp file — faster-whisper works with file paths
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        try:
            segments, info = self._model.transcribe(
                tmp_path,
                language=language,
                beam_size=3,                # balance speed/accuracy
                vad_filter=True,            # skip silent segments
                vad_parameters=dict(
                    min_silence_duration_ms=500,
                    threshold=0.5,
                ),
            )

            text = " ".join(seg.text.strip() for seg in segments).strip()

            if text:
                log.info(f"Transcribed ({info.language}, {info.duration:.1f}s): '{text}'")
                return text
            else:
                log.debug("Transcription empty — no speech detected")
                return None

        except Exception as e:
            log.error(f"Transcription failed: {e}")
            return None

        finally:
            Path(tmp_path).unlink(missing_ok=True)
