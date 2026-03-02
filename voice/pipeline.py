"""
Voice Pipeline

The full voice loop — from silence to speech and back.

States:
  IDLE      → listening for wake word
  LISTENING → recording utterance after wake word
  THINKING  → transcribing + querying backend
  SPEAKING  → playing Piper TTS response

The pipeline runs indefinitely until stopped.
Each cycle takes ~3-8 seconds on Pi 5 with base.en Whisper.

Audio signals:
  Wake detected  → short double-beep (300ms)
  Listening      → single low tone
  Thinking       → nothing (keep it clean)
  Speaking       → Piper voice output
"""
from __future__ import annotations
import asyncio
import logging
import os
import time
from enum import Enum, auto
from typing import Optional

log = logging.getLogger(__name__)


class PipelineState(Enum):
    IDLE      = auto()
    LISTENING = auto()
    THINKING  = auto()
    SPEAKING  = auto()
    ERROR     = auto()


class VoicePipeline:
    def __init__(
        self,
        backend_url: str       = "http://backend:8100",
        wake_phrase: str       = "hey_codex",
        wake_threshold: float  = 0.5,
        whisper_model: str     = "base.en",
        piper_voice: str       = "en_US-lessac-medium",
        language: str          = "en",
    ):
        self.backend_url    = backend_url
        self.wake_phrase    = wake_phrase
        self.wake_threshold = wake_threshold
        self.whisper_model  = whisper_model
        self.piper_voice    = piper_voice
        self.language       = language

        self.state          = PipelineState.IDLE
        self._running       = False
        self._wake_event    = asyncio.Event()

        # Components — lazy loaded
        self._detector   = None
        self._recorder   = None
        self._transcriber = None
        self._synthesizer = None
        self._client     = None

    def _setup(self):
        """Initialize all components."""
        from voice.wake.detector import WakeWordDetector
        from voice.whisper.recorder import AudioRecorder
        from voice.whisper.transcriber import WhisperTranscriber
        from voice.piper.synthesizer import PiperSynthesizer
        from voice.whisper.voice_client import VoiceBackendClient

        loop = asyncio.get_event_loop()

        def on_wake(score: float):
            log.info(f"Wake word fired (score={score:.3f})")
            loop.call_soon_threadsafe(self._wake_event.set)

        self._detector    = WakeWordDetector(
            wake_phrase=self.wake_phrase,
            on_wake=on_wake,
            threshold=self.wake_threshold,
        )
        self._recorder    = AudioRecorder()
        self._transcriber = WhisperTranscriber(
            model_size=self.whisper_model,
            device="cpu",
            compute_type="int8",
        )
        self._synthesizer = PiperSynthesizer(voice=self.piper_voice)
        self._client      = VoiceBackendClient(backend_url=self.backend_url)

    def _set_state(self, state: PipelineState):
        self.state = state
        log.info(f"State → {state.name}")

    def _beep(self, count: int = 1):
        """
        Play simple beep tones as audio feedback.
        Non-blocking — runs in executor so it doesn't stall the async loop.
        """
        try:
            import pyaudio
            import struct
            import math

            pa = pyaudio.PyAudio()
            stream = pa.open(
                format=pyaudio.paFloat32,
                channels=1,
                rate=22050,
                output=True,
            )

            freq   = 880 if count > 1 else 440
            dur    = 0.12
            vol    = 0.3
            n      = int(22050 * dur)
            gap    = int(22050 * 0.08)

            for i in range(count):
                tone  = [vol * math.sin(2 * math.pi * freq * t / 22050) for t in range(n)]
                tone += [0.0] * gap
                stream.write(struct.pack('<' + 'f' * len(tone), *tone))

            stream.stop_stream()
            stream.close()
            pa.terminate()
        except Exception as e:
            log.debug(f"Beep failed (non-fatal): {e}")

    async def _process_utterance(self):
        """Full cycle: record → transcribe → query → speak."""

        # Record
        self._set_state(PipelineState.LISTENING)
        loop = asyncio.get_event_loop()

        # Beep to signal we're listening (in executor so it doesn't block)
        await loop.run_in_executor(None, lambda: self._beep(2))

        audio_bytes = await loop.run_in_executor(None, self._recorder.record_utterance)

        if not audio_bytes:
            log.info("No speech captured — returning to idle")
            self._set_state(PipelineState.IDLE)
            return

        # Transcribe
        self._set_state(PipelineState.THINKING)
        text = await loop.run_in_executor(
            None,
            lambda: self._transcriber.transcribe(audio_bytes, language=self.language)
        )

        if not text:
            log.info("Transcription empty — returning to idle")
            self._synthesizer.speak("I didn't catch that.")
            self._set_state(PipelineState.IDLE)
            return

        log.info(f"You said: '{text}'")

        # Detect intent — voice note vs query
        is_note = any(text.lower().startswith(p) for p in [
            "note", "remember", "save", "store", "log",
            "make a note", "take a note", "write this down",
        ])

        if is_note:
            # Strip the trigger phrase and store as memory
            stripped = text
            for prefix in ["note that", "remember that", "remember", "note", "save", "store", "log"]:
                if stripped.lower().startswith(prefix):
                    stripped = stripped[len(prefix):].strip()
                    break

            ok = await self._client.ingest_voice_note(stripped)
            response = "Got it. I've stored that in the Codex." if ok else "I had trouble saving that note."
        else:
            # Query the Codex
            response = await self._client.query_and_respond(text)

        log.info(f"Response: '{response[:80]}{'…' if len(response) > 80 else ''}'")

        # Speak
        self._set_state(PipelineState.SPEAKING)
        await loop.run_in_executor(None, lambda: self._synthesizer.speak(response))
        self._set_state(PipelineState.IDLE)

    async def run(self):
        """Main pipeline loop. Runs until stop() is called."""
        self._setup()
        self._running = True

        # Check backend is up
        if not await self._client.health_check():
            log.warning("Backend not reachable — voice pipeline continuing but queries may fail")

        # Start wake word detector in background thread
        self._detector.start()

        log.info("━" * 50)
        log.info(f"  Voice pipeline active")
        log.info(f"  Wake phrase:  '{self.wake_phrase.replace('_', ' ')}'")
        log.info(f"  Whisper:      {self.whisper_model}")
        log.info(f"  Piper voice:  {self.piper_voice}")
        log.info("━" * 50)
        log.info("Listening for wake word...")

        # Announce startup
        asyncio.get_event_loop().run_in_executor(
            None, lambda: self._synthesizer.speak("Codex online.")
        )

        while self._running:
            try:
                # Wait for wake word — timeout so we can check _running
                await asyncio.wait_for(self._wake_event.wait(), timeout=1.0)
                self._wake_event.clear()

                if not self._running:
                    break

                await self._process_utterance()

            except asyncio.TimeoutError:
                continue  # normal — just checking _running flag
            except Exception as e:
                log.error(f"Pipeline error: {e}")
                self._set_state(PipelineState.ERROR)
                await asyncio.sleep(2)
                self._set_state(PipelineState.IDLE)

        self._detector.stop()
        log.info("Voice pipeline stopped")

    def stop(self):
        self._running = False
