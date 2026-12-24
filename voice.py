"""JARVIS voice mode (optional, offline).

Run with:  python voice.py
Press Enter, speak, JARVIS answers in text and out loud.
Voice is a separate optional layer: if the speech libraries are not
installed, JARVIS explains and text mode keeps working - voice must
never break the core. Install: pip install -r requirements-voice.txt
Windows 7 Sinhala TTS note: eSpeak-NG is silent there; classic
eSpeak 1.48 works (see core/tts.py).
"""

from core import stt, tts
from core.engine import respond


def main():
    engine = stt.available_engine()
    if engine is None:
        print("Offline speech engine ekak install wela na.")
        print("Install karanna: pip install -r requirements-voice.txt")
        print("Text mode eka digatama wada karanawa: python app.py")
        print("Phone eken nam web page eke mic button eka use karanna.")
        return
    print("JARVIS voice mode (%s). Enter obala katha karanna. "
          "'exit' type karala nawaththanna." % engine)
    while True:
        try:
            typed = input("Enter obanna katha karanna: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nHari, parissamin inna.")
            break
        if typed in {"exit", "quit"}:
            print("Hari, parissamin inna.")
            break
        try:
            heard = stt.listen()
        except stt.SpeechUnavailable as exc:
            print("JARVIS: %s" % exc)
            break
        except Exception:  # mic problems must not crash JARVIS
            print("JARVIS: Mic eken ahenne na. Ayeth try karanna, "
                  "nathnam text walin type karanna.")
            continue
        if not heard:
            print("JARVIS: Mata ahenne na. Ayeth kiyanna.")
            continue
        print("You said: %s" % heard)
        reply = respond(heard)
        print("JARVIS: %s" % reply)
        tts.speak(reply)


if __name__ == "__main__":
    main()
