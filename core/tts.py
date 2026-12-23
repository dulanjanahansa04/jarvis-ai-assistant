"""Offline text-to-speech for JARVIS.

Uses pyttsx3, which speaks through the computer's own voices, so it
works without internet. If it is not installed (or no voice is
available for the language), JARVIS prints the reply instead of
crashing. Note: Sinhala voices depend on the operating system;
English usually works out of the box.
"""


def speak(text: str) -> bool:
    """Speak text aloud. Returns True if spoken, False if unavailable."""
    try:
        import pyttsx3
    except ImportError:
        return False
    try:
        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
        return True
    except Exception:  # noqa: BLE001 - voice must never crash JARVIS
        return False
