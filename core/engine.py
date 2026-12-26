"""JARVIS core engine - one assistant, many doors.

Every interface (terminal, phone web page, voice, future bots) talks
to this one engine, so JARVIS is the same assistant everywhere.
Modules stay separate (the Emergent monolith lesson):
  language.py  Sinhala/Singlish/English lock
  commands.py  commands in all three languages
  brain.py     offline rule-based conversation
  model.py     swappable AI model interface (RWKV/GPT4All/API)
  memory.py    local JSON facts/notes/reminders/history, no database
  health.py    self-check + safe auto-repair
  stt.py/tts.py optional offline voice, never breaks the text core
"""

from core import health, language, memory
from core.commands import handle

_CLEAR_HISTORY = {
    "history makanna", "history eka makanna", "clear history",
    "delete history", "history මකන්න", "ඉතිහාසය මකන්න",
}


def respond(message):
    """Answer one message. Never raises: errors are logged, not fatal."""
    text = message or ""
    lang = language.detect(text)
    try:
        reply = handle(text)
    except Exception as exc:  # noqa: BLE001 - engine must not crash
        health.log_error("engine message: %r" % text, exc)
        return language.pick(
            lang,
            "පොඩි ප්‍රශ්නයක් වුණා, ඒත් මම තාම වැඩ කරනවා. "
            "'diagnose' කියලා type කරලා බලන්න.",
            "Podi prashnayak una, eth mama thama wada karanawa. "
            "'diagnose' kiyala type karala balanna.",
            "Something went wrong, but I'm still running. "
            "Type 'diagnose' to check my health.",
        )
    if reply == "EXIT":
        reply = language.pick(lang, "ආයුබෝවන්, පරිස්සමින් ඉන්න.",
                              "Hari, parissamin inna.", "Goodbye.")
    # Every turn goes into permanent history (brain swaps keep it),
    # except the clear-history command itself - saving that turn
    # would instantly resurrect one entry after erasing.
    if text.strip().lower() not in _CLEAR_HISTORY:
        memory.add_history(text, reply)
    return reply
