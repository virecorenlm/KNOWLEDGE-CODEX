FROM python:3.11-slim

WORKDIR /app

# System deps for audio + Whisper
RUN apt-get update && apt-get install -y \
    portaudio19-dev \
    libportaudio2 \
    libasound2-dev \
    ffmpeg \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY ../requirements.txt /app/voice_requirements.txt
RUN pip install --no-cache-dir -r /app/voice_requirements.txt

# Copy full voice package
COPY .. /app/voice

WORKDIR /app

RUN mkdir -p /app/models

ENV BACKEND_URL=http://backend:8100
ENV WHISPER_MODEL=base.en
ENV PIPER_VOICE=en_US-lessac-medium
ENV WAKE_PHRASE=hey_codex
ENV LOG_LEVEL=INFO

# Audio device passthrough required: --device /dev/snd:/dev/snd
CMD ["python", "-m", "voice.main"]
