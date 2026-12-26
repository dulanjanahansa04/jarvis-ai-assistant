FROM python:3.12-slim
WORKDIR /app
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
CMD ["python", "server.py"]
