"""JARVIS voice mode (Phase 2).

Run with:  python voice.py
Press Enter, speak, and JARVIS answers in text and out loud.
Type 'exit' and press Enter to quit. Voice is fully offline;
install the optional voice libraries first:
    pip install -r requirements-voice.txt
"""

from core import stt, tts
from core.engine import respond


def main() -> None:
    engine = stt.available_engine()
    if engine is None:
        print(
            "No offline speech engine installed yet.\n"
            "Run: pip install -r requirements-voice.txt\n"
            "Text mode still works: python app.py"
        )
        return
    print(f"JARVIS voice mode ({engine}). Press Enter and speak. Type 'exit' to quit.")
    while True:
        try:
            typed = input("Press Enter to speak: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break
        if typed in {"exit", "quit"}:
            print("Goodbye.")
            break
        try:
            heard = stt.listen()
        except stt.SpeechUnavailable as exc:
            print(f"JARVIS: {exc}")
            break
        if not heard:
            print("JARVIS: I didn't catch that. Try again.")
            continue
        print(f"You said: {heard}")
        reply = respond(heard)
        print(f"JARVIS: {reply}")
        tts.speak(reply)


if __name__ == "__main__":
    main()
