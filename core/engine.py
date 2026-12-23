"""JARVIS core engine.

Every interface (terminal, web server, future WhatsApp/Telegram/mobile
clients) talks to this one engine, so JARVIS is the same assistant
everywhere instead of a separate program on each device.
"""

from core import health
from core.commands import handle


def respond(message: str) -> str:
    """Answer one message. Never raises: errors are logged, not fatal."""
    try:
        reply = handle(message)
    except Exception as exc:  # noqa: BLE001 - engine must not crash
        health.log_error(f"engine message: {message!r}", exc)
        return (
            "Something went wrong, but I'm still running. "
            "Type 'diagnose' to check my health."
        )
    if reply == "EXIT":
        return "Goodbye."
    return reply
