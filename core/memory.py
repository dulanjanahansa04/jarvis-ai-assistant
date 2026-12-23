"""Simple local memory for JARVIS.

Facts and notes are stored as JSON on this computer only.
The data file is listed in .gitignore and must never be committed,
because it can contain personal information.
"""

import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
MEMORY_FILE = DATA_DIR / "user_memory.json"


def _load() -> dict:
    if not MEMORY_FILE.exists():
        return {"facts": {}, "notes": []}
    try:
        data = json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        # Self-repair: keep the corrupted file as a backup, start fresh
        # instead of crashing or silently losing the original.
        from datetime import datetime

        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        try:
            MEMORY_FILE.rename(MEMORY_FILE.with_suffix(f".corrupt-{stamp}.json"))
        except OSError:
            pass
        return {"facts": {}, "notes": []}
    except OSError:
        return {"facts": {}, "notes": []}
    data.setdefault("facts", {})
    data.setdefault("notes", [])
    return data


def _save(data: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MEMORY_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def remember(key: str, value: str) -> None:
    data = _load()
    data["facts"][key.strip().lower()] = value.strip()
    _save(data)


def recall(key: str):
    return _load()["facts"].get(key.strip().lower())


def all_facts() -> dict:
    return dict(_load()["facts"])


def add_note(text: str) -> None:
    data = _load()
    data["notes"].append(text.strip())
    _save(data)


def all_notes() -> list:
    return list(_load()["notes"])
