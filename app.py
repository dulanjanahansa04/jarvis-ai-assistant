"""JARVIS - personal AI assistant (complete offline core).

Run with:  python app.py
Sinhala, Singlish ho English walin type karanna. 'udaw' / 'help'
kiyala type karanna commands balanna, 'exit' nawaththanna.
Works fully offline, no API key, no model download needed.
"""

from core.engine import respond


def main():
    print("JARVIS online. Ayubowan!")
    print("Sinhala / Singlish / English walin type karanna. "
          "'udaw' = commands, 'exit' = nawaththanna.")
    while True:
        try:
            command = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nHari, parissamin inna.")
            break
        reply = respond(command)
        print("JARVIS: %s" % reply)
        if command.strip().lower() in {"exit", "quit", "bye",
                                        "nawaththanna"}:
            break


if __name__ == "__main__":
    main()
