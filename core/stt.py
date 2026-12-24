"""Offline speech-to-text for JARVIS. Optional; never breaks text.

Local engines only - voice must work without internet:
1. faster-whisper (multilingual, incl. Sinhala; heavier, best quality)
2. vosk (very light, small models; language depends on the model)

If neither is installed, JARVIS says so clearly (in Singlish and
English) and keeps working with text instead of crashing. Install
options are in requirements-voice.txt. On the phone web page, the
browser's own microphone button works without any of this.
"""

import os


class SpeechUnavailable(Exception):
    """Raised when no offline speech engine / microphone is available."""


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
