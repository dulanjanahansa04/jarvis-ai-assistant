"""Self-diagnosis and safe self-repair for JARVIS.

JARVIS should keep running when something goes wrong:
- errors are logged locally instead of crashing the program
- known, safe problems are repaired automatically
  (missing folders, a corrupted memory file)
- `diagnose` reports what is healthy and what is not

It deliberately does NOT rewrite its own code unsupervised.
Code changes still need a human (or a reviewed AI patch with tests
and a backup to roll back to), because an unsupervised self-edit
can make a small bug much worse.
"""

import traceback
from datetime import datetime
from pathlib import Path

from core import memory

LOG_DIR = memory.DATA_DIR / "logs"
ERROR_LOG = LOG_DIR / "errors.log"


def log_error(context: str, exc: BaseException) -> None:
    """Append an error to the local log. Never raises."""
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().isoformat(timespec="seconds")
        with ERROR_LOG.open("a", encoding="utf-8") as fh:
            fh.write(f"\n[{stamp}] {context}\n")
            fh.write("".join(traceback.format_exception(exc)))
    except OSError:
        pass  # Logging must never crash JARVIS.


def error_count() -> int:
    try:
        return ERROR_LOG.read_text(encoding="utf-8").count("\n[")
    except OSError:
        return 0


def diagnose() -> list:
    """Run health checks, repairing safe problems. Returns report lines."""
    report = []

    # Data folder + memory file
    try:
        memory.DATA_DIR.mkdir(parents=True, exist_ok=True)
        facts = memory.all_facts()
        memory.all_notes()
        report.append(f"Memory: OK ({len(facts)} facts saved)")
    except Exception as exc:  # noqa: BLE001 - diagnose must not crash
        log_error("diagnose/memory", exc)
        report.append(f"Memory: PROBLEM ({exc})")

    # Log folder writable
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        report.append(f"Error log: OK ({error_count()} past errors logged)")
    except OSError as exc:
        report.append(f"Error log: PROBLEM ({exc})")

    # Core files present
    root = Path(__file__).resolve().parent.parent
    for rel in ("app.py", "core/commands.py", "core/memory.py"):
        report.append(f"{rel}: {'OK' if (root / rel).exists() else 'MISSING'}")

    return report
