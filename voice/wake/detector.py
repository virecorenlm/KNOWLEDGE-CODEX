"""
Wake Word Detector

Listens continuously on the microphone using OpenWakeWord.
When the wake phrase is detected, fires a callback so the
STT pipeline can start recording.

Default wake word: "hey codex"
OpenWakeWord supports custom models — see docs/VOICE.md

Audio flow:
  mic → pyaudio stream → 80ms chunks → OpenWakeWord → callback
"""
from __future__ import annotations
import logging
import threading
import time
from typing import Callable, Optional

import numpy as np

log = logging.getLogger(__name__)

SAMPLE_RATE     = 16000   # OpenWakeWord expects 16kHz
CHUNK_MS        = 80      # ms per chunk — OWW sweet spot
CHUNK_SAMPLES   = int(SAMPLE_RATE * CHUNK_MS / 1000)  # 1280 samples
ACTIVATION_THRESHOLD = 0.5


class WakeWordDetector:
    """
    Continuously listens for the wake word.
    Calls on_wake() when detected, passing the detection score.
    """

    def __init__(
        self,
        wake_phrase: str = "hey_codex",
        on_wake: Optional[Callable[[float], None]] = None,
        threshold: float = ACTIVATION_THRESHOLD,
    ):
        self.wake_phrase = wake_phrase
        self.on_wake = on_wake
        self.threshold = threshold
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._model = None
        self._cooldown_until = 0.0  # prevent rapid re-triggers

    def _load_model(self):
        """Load OpenWakeWord model — lazy so import errors surface cleanly."""
        try:
            from openwakeword.model import Model
            # Use the built-in "hey jarvis" model as fallback if custom not available
            # For production: train a custom "hey codex" model
            model_path = self._resolve_model_path()
            if model_path:
                self._model = Model(wakeword_models=[model_path], inference_framework="onnx")
                log.info(f"Loaded custom wake model: {model_path}")
            else:
                # Fallback to built-in model
                self._model = Model(inference_framework="onnx")
                log.info("Using built-in wake word models")
        except ImportError:
            raise RuntimeError(
                "openwakeword not installed. Run: pip install openwakeword"
            )

    def _resolve_model_path(self) -> Optional[str]:
        """Look for a custom wake word model file."""
        import os
        from pathlib import Path
        candidates = [
            Path("/app/models/hey_codex.onnx"),
            Path("/app/models/hey_codex.tflite"),
            Path(os.getenv("WAKE_MODEL_PATH", "")),
        ]
        for p in candidates:
            if p and p.exists():
                return str(p)
        return None

    def _listen_loop(self):
        """Main audio capture + detection loop. Runs in background thread."""
        try:
            import pyaudio
        except ImportError:
            log.error("pyaudio not installed. Run: pip install pyaudio")
            return

        pa = pyaudio.PyAudio()
        stream = pa.open(
            rate=SAMPLE_RATE,
            channels=1,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=CHUNK_SAMPLES,
        )

        log.info(f"Wake word detector active — listening for '{self.wake_phrase}'")

        try:
            while self._running:
                raw = stream.read(CHUNK_SAMPLES, exception_on_overflow=False)
                audio = np.frombuffer(raw, dtype=np.int16)

                # OpenWakeWord prediction
                predictions = self._model.predict(audio)

                for model_name, score in predictions.items():
                    if score >= self.threshold:
                        now = time.time()
                        if now < self._cooldown_until:
                            continue  # still in cooldown
                        self._cooldown_until = now + 2.0  # 2s cooldown
                        log.info(f"Wake word detected: '{model_name}' score={score:.3f}")
                        if self.on_wake:
                            self.on_wake(float(score))
        except Exception as e:
            log.error(f"Wake word listener crashed: {e}")
        finally:
            stream.stop_stream()
            stream.close()
            pa.terminate()

    def start(self):
        self._load_model()
        self._running = True
        self._thread = threading.Thread(target=self._listen_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=3)
        log.info("Wake word detector stopped")
