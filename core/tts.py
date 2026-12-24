"""Offline text-to-speech for JARVIS. Optional; never breaks text.

Engines, in order:
1. pyttsx3 - the computer's own voices (works offline).
2. Classic eSpeak - important on Dulanjan's Windows 7 PC: eSpeak-NG
   was silent there, but classic eSpeak 1.48 spoke Sinhala. Set
   JARVIS_ESPEAK_PATH to the classic espeak.exe if it is not on PATH,
   e.g.  JARVIS_ESPEAK_PATH=C:\\Program Files\\eSpeak\\command_line\\espeak.exe

If neither is available, speak() returns False and JARVIS simply
prints the reply instead of crashing.
"""

import os
import shutil
import subprocess

from core import language


def _espeak_path():
    configured = os.environ.get("JARVIS_ESPEAK_PATH", "").strip()
    if configured:
        return configured
    return shutil.which("espeak")  # classic eSpeak binary name


def available_engine():
    try:
        import pyttsx3  # noqa: F401
        return "pyttsx3 (computer voices)"
    except Exception:
        pass
    if _espeak_path():
        return "eSpeak (classic)"
    if shutil.which("espeak-ng"):
        return ("eSpeak-NG only (note: silent on Windows 7 - "
                "install classic eSpeak 1.48 for Sinhala)")
    return "not installed (optional, text still works)"


def speak(text, lang=None):
    """Speak text aloud. Returns True if spoken, False if unavailable."""
    lang = lang or language.detect(text)
    # 1) pyttsx3
    try:
        import pyttsx3
        engine = pyttsx3.init()
        # Dulanjan's chosen speech speed from his ChatGPT chats.
        try:
            engine.setProperty(
                "rate", int(os.environ.get("JARVIS_SPEECH_RATE", "195")))
        except Exception:
            pass
        engine.say(text)
        engine.runAndWait()
        return True
    except Exception:  # noqa: BLE001 - voice must never crash JARVIS
        pass
    # 2) classic eSpeak (Sinhala voice 'si')
    espeak = _espeak_path()
    if espeak:
        voice = "si" if lang in (language.SINHALA, language.SINGLISH) \
            else "en"
        try:
            subprocess.run(
                [espeak, "-v", voice, "-s",
                 os.environ.get("JARVIS_SPEECH_RATE", "195"), text],
                timeout=60, check=False,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            return True
        except Exception:  # noqa: BLE001
            return False
    return False
