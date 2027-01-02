FROM python:3.12-slim
WORKDIR /app
# Tor client for JARVIS's read-only Tor browser access
# (core/tor_browser.py). Client only - never a relay/exit node.
RUN apt-get update \
 && apt-get install -y --no-install-recommends tor ca-certificates \
 && rm -rf /var/lib/apt/lists/*
# Voice-command transcription (recorded audio -> text on the server).
# Installed before COPY so code changes do not reinstall it.
COPY requirements-server.txt .
RUN pip install --no-cache-dir -r requirements-server.txt
# Bake the tiny whisper model (~75 MB) into the image: the free-tier
# filesystem is wiped on restart, so downloading on first use would
# repeat (slowly) after every restart.
ENV JARVIS_WHISPER_MODEL=tiny \
    JARVIS_WHISPER_CACHE=/app/models \
    JARVIS_WHISPER_LOCAL_ONLY=1 \
    HF_HUB_DISABLE_XET=1
RUN python -c "from faster_whisper import WhisperModel; \
WhisperModel('tiny', device='cpu', compute_type='int8', \
download_root='/app/models')"
COPY . .
ENV PYTHONUNBUFFERED=1
# Tor (SOCKS5 9050) + server. No trailing comment on CMD:
# Docker would treat the JSON array as a shell command.
CMD ["sh", "start.sh"]
