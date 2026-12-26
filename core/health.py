"""Self-diagnosis and safe self-repair for JARVIS.

JARVIS keeps running when something goes wrong:
- errors are logged locally instead of crashing the program
- known, safe problems are repaired automatically (missing folders,
  a corrupted memory file backed up and recreated)
- `diagnose` reports what is healthy and what is not

Self-healing policy (honest limits): JARVIS does NOT rewrite its own
code unsupervised - the old auto-bug-fixer destroyed program logic.
Any future AI-assisted repair must follow this order:
  1. propose the fix and show it to Dulanjan
  2. run the tests
  3. keep a backup of the old code
  4. roll back automatically if tests fail
  5. apply/push only with Dulanjan's approval
"""

import traceback
from datetime import datetime
from pathlib import Path

from core import memory


def log_dir():
    return memory.data_dir() / "logs"


def error_log():
    return log_dir() / "errors.log"


# Older names, kept for compatibility.
LOG_DIR = log_dir()
ERROR_LOG = error_log()


def log_error(context, exc):
    """Append an error to the local log. Never raises."""
    try:
        log_dir().mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().isoformat(timespec="seconds")
        with error_log().open("a", encoding="utf-8") as fh:
            fh.write("\n[%s] %s\n" % (stamp, context))
            fh.write("".join(traceback.format_exception(
                type(exc), exc, exc.__traceback__)))
    except OSError:
        pass  # Logging must never crash JARVIS.


def error_count():
    try:
        return error_log().read_text(encoding="utf-8").count("\n[")
    except OSError:
        return 0


def diagnose():
    """Run health checks, repairing safe problems. Returns report lines."""
    report = []

    try:
        memory.data_dir().mkdir(parents=True, exist_ok=True)
        facts = memory.all_facts()
        notes = memory.all_notes()
        reminders = memory.all_reminders()
        report.append(
            "Memory: OK (%d facts, %d notes, %d reminders, %s)"
            % (len(facts), len(notes), len(reminders),
               memory.backend_name()))
        report.append(
            "History: %d katha turns save wela thiyenawa (%s) - "
            "brain eka maru kalath mathaka thiyenawa"
            % (len(memory.all_history()), memory.backend_name()))
    except Exception as exc:  # noqa: BLE001 - diagnose must not crash
        log_error("diagnose/memory", exc)
        report.append("Memory: PROBLEM (%s)" % exc)

    try:
        log_dir().mkdir(parents=True, exist_ok=True)
        report.append("Error log: OK (%d past errors logged)"
                      % error_count())
    except OSError as exc:
        report.append("Error log: PROBLEM (%s)" % exc)

    # AI model (optional - rule brain always works)
    try:
        from core import model
        report.append("AI model: %s" % model.status())
    except Exception as exc:  # noqa: BLE001
        report.append("AI model: PROBLEM (%s) - rule brain still works"
                      % exc)

    # Voice (optional - text core never depends on it)
    try:
        from core import stt, tts
        report.append("Voice in (STT): %s"
                      % (stt.available_engine() or "not installed (optional)"))
        engine = tts.available_engine()
        if engine.startswith("not installed"):
            report.append(
                "Voice out: browser voice reply thiyenawa "
                "(Voice reply toggle eken on karanna; default off). "
                "Server TTS optional, install karala na - "
                "eka prashnayak newei")
        else:
            report.append(
                "Voice out: browser voice reply thiyenawa "
                "(Voice reply toggle, default off); server TTS: %s"
                % engine)
    except Exception as exc:  # noqa: BLE001
        report.append("Voice: PROBLEM (%s) - text still works" % exc)

    # Self-update proposals: pending count + GitHub token presence
    # (never the token value).
    try:
        from core import proposals
        report.append(
            "Proposals: %d pending (approve kaloth witharai code "
            "wenas wenne); GitHub token: %s"
            % (len(proposals.pending_proposals()),
               "set karala thiyenawa" if proposals.github_token()
               else "set karala na (approve kalath apply wenne na)"))
    except Exception as exc:  # noqa: BLE001
        report.append("Proposals: PROBLEM (%s)" % exc)

    # Weather sources + last failure reason (diagnose only; no
    # live lookup here, diagnose must stay fast and offline-safe).
    try:
        from core import weather
        if not weather.enabled():
            report.append("Weather: OFF (JARVIS_SEARCH=off)")
        elif weather.last_error():
            report.append(
                "Weather: Open-Meteo + wttr.in fallback; anthima "
                "error eka: %s" % weather.last_error())
        else:
            report.append(
                "Weather: OK (Open-Meteo, wttr.in fallback; "
                "Dubai coords hardcoded)")
    except Exception as exc:  # noqa: BLE001
        report.append("Weather: PROBLEM (%s)" % exc)

    root = Path(__file__).resolve().parent.parent
    for rel in ("app.py", "server.py", "core/engine.py",
                "core/commands.py", "core/brain.py", "core/model.py",
                "core/memory.py", "core/language.py"):
        report.append("%s: %s" % (rel, "OK" if (root / rel).exists()
                                  else "MISSING"))
    privacy = (
        "Privacy: no telemetry. Face/voice templates oyage phone "
        "browser ekema witharai, cloud ekata yanne na. Command "
        "audio oyage server eke therum aran makala danawa, save "
        "wenne na. Search prashna witharai search sources walata "
        "yanne")
    try:
        from core import model
        if model.api_configured():
            privacy += (
                ". Free API brain eka ON: prashnayai langadi katha "
                "history ekai API provider ekata yanawa uththara "
                "denna; memory/history JARVIS gawama permanent")
        elif model.current_name() in ("api", "deepseek"):
            privacy += (
                ". API brain eka select karala eth JARVIS_API_KEY "
                "na, e nisa offline brain eken wada")
    except Exception:  # noqa: BLE001 - diagnose must not crash
        pass
    report.append(privacy)
    return report
