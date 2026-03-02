FROM python:3.11-slim

WORKDIR /app

# Piper TTS binary
RUN apt-get update && apt-get install -y \
    wget \
    portaudio19-dev \
    libportaudio2 \
    libasound2-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Piper binary
RUN ARCH=$(dpkg --print-architecture) && \
    wget -q "https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_${ARCH}.tar.gz" \
    -O /tmp/piper.tar.gz && \
    tar -xzf /tmp/piper.tar.gz -C /usr/local/bin && \
    rm /tmp/piper.tar.gz && \
    chmod +x /usr/local/bin/piper

RUN mkdir -p /app/voices

ENV PIPER_VOICES_DIR=/app/voices
ENV PIPER_VOICE=en_US-lessac-medium

# Piper runs as a subprocess from the voice service
# This Dockerfile is for standalone Piper if needed
CMD ["echo", "Piper ready — use as subprocess from voice pipeline"]
