"""Offline speech-to-text for JARVIS. Optional; never breaks text.

Local engines only - voice must work without internet:
1. faster-whisper (multilingual, incl. Sinhala; heavier, best quality)
2. vosk (very light, small models; language depends on the model)

If neither is installed, JARVIS says so clearly (in Singlish and
English) and keeps working with text instead of crashing. Install
options are in requirements-voice.txt. On the phone web page, the
browser's own microphone button works without any of this.
"""

import io
import os
import threading


class SpeechUnavailable(Exception):
    """Raised when no offline speech engine / microphone is available."""


_MODEL = None
_MODEL_LOCK = threading.Lock()


def _load_model():
    """Load (once) the faster-whisper model used for uploaded audio.

    Default is the tiny model: the cloud free tier has little RAM/CPU,
    and a short command does not need a big model. The model is
    downloaded on first use into JARVIS_WHISPER_CACHE (the Docker
    image pre-downloads it at build time, because the free-tier
    filesystem is wiped on every restart).
    """
    global _MODEL
    with _MODEL_LOCK:
        if _MODEL is not None:
            return _MODEL
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise SpeechUnavailable(
                "Server eke speech engine eka install wela na. "
                "Voice command wada na, eth type karanna puluwan."
            ) from exc
        model_name = os.environ.get("JARVIS_WHISPER_MODEL", "tiny")
        cache = os.environ.get("JARVIS_WHISPER_CACHE") or None
        try:
            _MODEL = WhisperModel(
                model_name, device="cpu", compute_type="int8",
                download_root=cache, cpu_threads=1, num_workers=1,
                local_files_only=bool(
                    os.environ.get("JARVIS_WHISPER_LOCAL_ONLY")))
        except Exception as exc:  # download / load failure: never crash
            raise SpeechUnavailable(
                "Speech model eka load karanna bari una. "
                "Tikakin ayeth try karanna, nathnam type karanna."
            ) from exc
        return _MODEL


def transcribe_bytes(data, language=None):
    """Transcribe uploaded audio bytes (m4a/webm/wav from the phone).

    Returns (text, detected_language). Raises SpeechUnavailable with
    a Singlish message when the engine/model is unavailable or the
    audio cannot be decoded. Audio is processed in memory only -
    it is never written to disk or stored.
    """
    if not data:
        raise SpeechUnavailable("Audio ekak ahuwe na. Ayeth katha karanna.")
    model = _load_model()
    lang = language or os.environ.get("JARVIS_WHISPER_LANGUAGE") or None
    # One transcription at a time: free-tier RAM cannot hold two.
    with _MODEL_LOCK:
        try:
            segments, info = model.transcribe(
                io.BytesIO(data), language=lang, beam_size=1,
                vad_filter=False)
            text = " ".join(s.text for s in segments).strip()
        except Exception as exc:
            raise SpeechUnavailable(
                "Katahada therum ganna bari una. Sadda adu thanaka, "
                "phone eka langa thiyagena ayeth katha karanna."
            ) from exc
    return text, getattr(info, "language", None)


def available_engine():
    """Return the name of the installed offline STT engine, or None."""
    try:
        import faster_whisper  # noqa: F401

        return "faster-whisper"
    except ImportError:
        pass
    try:
        import vosk  # noqa: F401

        return "vosk"
    except ImportError:
        return None


def record(seconds: float = 5.0, sample_rate: int = 16000):
    """Record from the microphone. Returns a float32 numpy array."""
    try:
        import sounddevice as sd
    except ImportError as exc:
        raise SpeechUnavailable(
            "Microphone support eka install wela na. "
            "Run: pip install -r requirements-voice.txt"
        ) from exc
    frames = int(seconds * sample_rate)
    audio = sd.rec(frames, samplerate=sample_rate, channels=1, dtype="float32")
    sd.wait()
    return audio.flatten()


def transcribe(audio, language: str = None) -> str:
    """Transcribe recorded audio offline. language e.g. 'si' or 'en'."""
    engine = available_engine()
    if engine is None:
        raise SpeechUnavailable(
            "Offline speech engine ekak install wela na. "
            "Run: pip install -r requirements-voice.txt "
            "(text mode eka digatama wada karanawa)"
        )
    if engine == "faster-whisper":
        from faster_whisper import WhisperModel

        model_name = os.environ.get("JARVIS_WHISPER_MODEL", "small")
        model = WhisperModel(model_name, device="cpu", compute_type="int8")
        segments, _info = model.transcribe(audio, language=language)
        return " ".join(segment.text for segment in segments).strip()
    raise SpeechUnavailable(
        "Vosk is installed but needs a model folder set in JARVIS_VOSK_MODEL. "
        "See README voice section."
    )


def listen(seconds: float = 5.0, language: str = None) -> str:
    """Record once and return the transcribed text."""
    return transcribe(record(seconds), language=language)
