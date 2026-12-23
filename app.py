"""JARVIS - personal AI assistant (Phase 1 MVP).

Run with:  python app.py
Type 'help' for commands, 'exit' to quit.
"""

from core.commands import handle


def main() -> None:
    print("JARVIS online. Type 'help' for commands, 'exit' to quit.")
    while True:
        try:
            command = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break
        reply = handle(command)
        if reply == "EXIT":
            print("JARVIS: Goodbye.")
            break
        print(f"JARVIS: {reply}")


if __name__ == "__main__":
    main()
