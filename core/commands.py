"""Command handling for JARVIS (Phase 1 MVP: text commands)."""

import re
import socket
import webbrowser
from datetime import datetime

from core import health, memory

SITES = {
    "google": "https://www.google.com",
    "youtube": "https://www.youtube.com",
    "github": "https://github.com",
    "facebook": "https://www.facebook.com",
}

HELP = """Commands:
  help                     - show this help
  time                     - current time
  date                     - today's date
  remember my <key> is <value>  - save a fact (e.g. remember my name is Dulanjan)
  what is my <key>         - recall a saved fact
  facts                    - show everything I remember
  note <text>              - save a note
  notes                    - show saved notes
  open <site>              - open google / youtube / github / facebook (needs internet)
  search <words>           - search the web (needs internet)
  status                   - check if internet is available
  diagnose                 - self-check and safe auto-repair
  exit                     - quit

Everything else works fully offline."""


def is_online(timeout: float = 2.0) -> bool:
    """Best-effort internet check. JARVIS works offline either way."""
    try:
        with socket.create_connection(("8.8.8.8", 53), timeout=timeout):
            return True
    except OSError:
        return False


def handle(command: str) -> str:
    """Run one command and return JARVIS's reply. Returns 'EXIT' to quit."""
    text = command.strip()
    lower = text.lower()

    if not text:
        return "Yes? Type 'help' to see what I can do."
    if lower in {"exit", "quit", "bye"}:
        return "EXIT"
    if lower == "help":
        return HELP
    if lower in {"hello", "hi", "hey"}:
        name = memory.recall("name")
        return f"Hello{', ' + name if name else ''}. How can I help?"
    if lower == "time":
        return "The time is " + datetime.now().strftime("%I:%M %p") + "."
    if lower == "date":
        return "Today is " + datetime.now().strftime("%A, %d %B %Y") + "."

    match = re.match(r"remember (?:my )?(.+?) is (.+)", text, re.IGNORECASE)
    if match:
        key, value = match.group(1), match.group(2)
        memory.remember(key, value)
        return f"Got it. I'll remember your {key.strip().lower()} is {value.strip()}."

    match = re.match(r"what is my (.+?)\??$", text, re.IGNORECASE)
    if match:
        key = match.group(1)
        value = memory.recall(key)
        if value is None:
            return f"I don't know your {key.strip().lower()} yet. Tell me: remember my {key.strip().lower()} is ..."
        return f"Your {key.strip().lower()} is {value}."

    if lower == "facts":
        facts = memory.all_facts()
        if not facts:
            return "I don't remember anything yet."
        return "\n".join(f"- {k}: {v}" for k, v in facts.items())

    if lower.startswith("note "):
        memory.add_note(text[5:])
        return "Note saved."
    if lower == "notes":
        notes = memory.all_notes()
        if not notes:
            return "No notes saved yet."
        return "\n".join(f"{i}. {n}" for i, n in enumerate(notes, 1))

    if lower in {"diagnose", "selftest", "health"}:
        lines = health.diagnose()
        online = "Online" if is_online() else "Offline (core still works)"
        return "Self-check:\n" + "\n".join("- " + line for line in lines) + f"\n- Internet: {online}"

    if lower == "status":
        if is_online():
            return "Online. All commands are available."
        return "Offline. Core commands, memory and notes still work; web commands need internet."

    if lower.startswith("open "):
        site = lower[5:].strip()
        url = SITES.get(site)
        if url is None:
            return f"I don't know how to open '{site}' yet. Try: " + ", ".join(SITES)
        if not is_online():
            return "You're offline, so I can't open websites right now. Everything else still works."
        webbrowser.open(url)
        return f"Opening {site}..."

    if lower.startswith("search "):
        query = text[7:].strip()
        if not is_online():
            return "You're offline, so I can't search the web right now. Everything else still works."
        webbrowser.open("https://www.google.com/search?q=" + query.replace(" ", "+"))
        return f"Searching for '{query}'..."

    return "I don't understand that yet. Type 'help' to see what I can do."
