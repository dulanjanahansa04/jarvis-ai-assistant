"""JARVIS - personal AI assistant (Phase 1 MVP).

Run with:  python app.py
Type 'help' for commands, 'exit' to quit.
"""

from core import health
from core.commands import handle


def main() -> None:
    print("JARVIS online. Type 'help' for commands, 'exit' to quit.")
    while True:
        try:
            command = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break
        try:
            reply = handle(command)
        except Exception as exc:  # noqa: BLE001 - JARVIS must not crash
            health.log_error(f"command: {command!r}", exc)
            reply = (
                "Something went wrong with that command, but I'm still "
                "running. I logged the error - type 'diagnose' to check "
                "my health."
            )
        if reply == "EXIT":
            print("JARVIS: Goodbye.")
            break
        print(f"JARVIS: {reply}")


if __name__ == "__main__":
    main()
