"""Local memory for JARVIS. No database is required, ever.

Lesson from the Emergent build: MongoDB was a mandatory dependency, so
the whole assistant died when the database was missing. Here memory is
one small JSON file on this computer only:

- facts     ("remember my name is ...")
- notes
- reminders (a simple list Dulanjan can add to and tick off)
- history   (optional; set JARVIS_HISTORY=off to disable)

If the file is corrupted it is backed up and recreated instead of
crashing (self-healing). The data folder is git-ignored and must never
be committed, because it can contain personal information.
Set JARVIS_DATA_DIR to store it somewhere else (e.g. a persistent
cloud disk).
"""

import json
import os
from datetime import datetime
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_MAX_HISTORY = 200


def data_dir():
    override = os.environ.get("JARVIS_DATA_DIR")
    return Path(override) if override else _ROOT / "data"


# Kept for older code/tests that imported these names.
DATA_DIR = data_dir()
MEMORY_FILE = DATA_DIR / "user_memory.json"


def memory_file():
    return data_dir() / "user_memory.json"


def _empty():
    return {"facts": {}, "notes": [], "reminders": [], "history": []}


def _load():
    path = memory_file()
    if not path.exists():
        return _empty()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("memory file is not an object")
    except (ValueError, UnicodeDecodeError):
        # Self-repair: keep the corrupted file as a backup, start fresh
        # instead of crashing or silently losing the original.
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        try:
            path.rename(path.with_suffix(".corrupt-%s.json" % stamp))
        except OSError:
            pass
        return _empty()
    except OSError:
        return _empty()
    empty = _empty()
    for key in empty:
        if not isinstance(data.get(key), type(empty[key])):
            data[key] = empty[key]
    return data


def _save(data):
    folder = data_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = memory_file()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    tmp.replace(path)  # atomic: a crash mid-write cannot corrupt memory


# --- facts ---------------------------------------------------------------

def remember(key, value):
    data = _load()
    data["facts"][key.strip().lower()] = value.strip()
    _save(data)


def recall(key):
    return _load()["facts"].get(key.strip().lower())


def forget(key):
    data = _load()
    existed = data["facts"].pop(key.strip().lower(), None) is not None
    if existed:
        _save(data)
    return existed


def all_facts():
    return dict(_load()["facts"])


# --- notes ---------------------------------------------------------------

def add_note(text):
    data = _load()
    data["notes"].append(text.strip())
    _save(data)


def all_notes():
    return list(_load()["notes"])


# --- reminders -----------------------------------------------------------

def add_reminder(text):
    data = _load()
    data["reminders"].append(
        {"text": text.strip(), "done": False,
         "added": datetime.now().isoformat(timespec="seconds")}
    )
    _save(data)


def all_reminders():
    return list(_load()["reminders"])


def complete_reminder(index):
    """Mark reminder number `index` (1-based) done. Returns its text."""
    data = _load()
    if 1 <= index <= len(data["reminders"]):
        item = data["reminders"].pop(index - 1)
        _save(data)
        return item.get("text", "")
    return None


# --- history (optional, local only) --------------------------------------

def history_enabled():
    return os.environ.get("JARVIS_HISTORY", "on").strip().lower() not in {
        "off", "no", "0", "false",
    }


def add_history(user_text, reply_text):
    if not history_enabled():
        return
    try:
        data = _load()
        data["history"].append(
            {"at": datetime.now().isoformat(timespec="seconds"),
             "user": user_text, "jarvis": reply_text}
        )
        data["history"] = data["history"][-_MAX_HISTORY:]
        _save(data)
    except OSError:
        pass  # history must never break a reply


def clear_history():
    data = _load()
    data["history"] = []
    _save(data)
