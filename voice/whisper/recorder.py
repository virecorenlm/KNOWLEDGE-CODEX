"""
Audio Recorder

After wake word fires, records the user's utterance.
Uses voice activity detection (VAD) to know when they've stopped speaking —
no fixed-length recording, it listens until silence.

Flow:
  wake_detected → start_recording → VAD monitors energy → silence → stop → return audio bytes
"""
from __future__ import annotations
import io
import logging
import wave
from typing import Optional

import numpy as np

log = logging.getLogger(__name__)

SAMPLE_RATE      = 16000
CHANNELS         = 1
CHUNK_MS         = 30       # ms per VAD chunk
CHUNK_SAMPLES    = int(SAMPLE_RATE * CHUNK_MS / 1000)

# VAD thresholds
SILENCE_THRESHOLD = 300     # RMS below this = silence
SILENCE_DURATION  = 1.2     # seconds of silence before stopping
MAX_DURATION      = 30.0    # max recording length seconds
PRE_ROLL_CHUNKS   = 5       # chunks to keep before speech starts (capture start of utterance)


class AudioRecorder:
    """
    Records a single utterance from the microphone.
    Returns raw WAV bytes ready for Whisper.
    """

    def record_utterance(
        self,
        prompt_callback=None,
        silence_threshold: int = SILENCE_THRESHOLD,
        silence_duration: float = SILENCE_DURATION,
        max_duration: float = MAX_DURATION,
    ) -> Optional[bytes]:
        """
        Record until silence. Returns WAV bytes or None if nothing captured.
        prompt_callback is called once speech starts (e.g. play a beep, light an LED).
        """
        try:
            import pyaudio
        except ImportError:
            raise RuntimeError("pyaudio not installed. Run: pip install pyaudio")

        pa = pyaudio.PyAudio()
        stream = pa.open(
            rate=SAMPLE_RATE,
            channels=CHANNELS,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=CHUNK_SAMPLES,
        )

        log.info("Recording utterance...")

        frames = []
        pre_roll = []
        speech_started = False
        silence_chunks = 0
        silence_chunks_needed = int(silence_duration * 1000 / CHUNK_MS)
        max_chunks = int(max_duration * 1000 / CHUNK_MS)
        total_chunks = 0

        try:
            while total_chunks < max_chunks:
                raw = stream.read(CHUNK_SAMPLES, exception_on_overflow=False)
                audio = np.frombuffer(raw, dtype=np.int16)
                rms = int(np.sqrt(np.mean(audio.astype(np.float32) ** 2)))
                total_chunks += 1

                is_speech = rms > silence_threshold

                if not speech_started:
                    # Keep a rolling pre-roll buffer
                    pre_roll.append(raw)
                    if len(pre_roll) > PRE_ROLL_CHUNKS:
                        pre_roll.pop(0)

                    if is_speech:
                        speech_started = True
                        frames.extend(pre_roll)
                        frames.append(raw)
                        if prompt_callback:
                            prompt_callback()
                        log.debug("Speech started")
                else:
                    frames.append(raw)
                    if is_speech:
                        silence_chunks = 0
                    else:
                        silence_chunks += 1
                        if silence_chunks >= silence_chunks_needed:
                            log.debug(f"Silence detected after {total_chunks} chunks — stopping")
                            break

        finally:
            stream.stop_stream()
            stream.close()
            pa.terminate()

        if not frames:
            log.info("No speech detected")
            return None

        # Pack into WAV bytes
        buf = io.BytesIO()
        with wave.open(buf, 'wb') as wf:
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(2)  # int16 = 2 bytes
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(b''.join(frames))

        audio_bytes = buf.getvalue()
        duration = len(frames) * CHUNK_MS / 1000
        log.info(f"Recorded {duration:.1f}s utterance ({len(audio_bytes)} bytes)")
        return audio_bytes
