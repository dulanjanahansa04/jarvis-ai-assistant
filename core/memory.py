"""Memory for JARVIS. No database is required, ever.

Lesson from the Emergent build: MongoDB was a mandatory dependency, so
the whole assistant died when the database was missing. Here memory is
one small JSON document. By default it lives in a local file only.
If DATABASE_URL is set (e.g. a free Neon/Supabase Postgres), the same
JSON document is stored in a one-row table instead, so memory survives
cloud restarts (Render free tier wipes the filesystem) and brain/model
swaps. The local file stays as a mirror/fallback: if the database is
unreachable JARVIS keeps working from the file and retries the
database on the next save. It never crashes because of the database.

- facts     ("remember my name is ...")
- notes
- reminders (a simple list Dulanjan can add to and tick off)
- learned   (Q&A Dulanjan taught JARVIS; capped, plain text only)
- history   (every conversation turn, capped; set JARVIS_HISTORY=off
             to disable). History lives in this same memory document,
             so with DATABASE_URL set it is permanent too: removing
             the free API brain later does NOT erase what was talked
             about - the rule/offline brain can still recall it.

If the file is corrupted it is backed up and recreated instead of
crashing (self-healing). The data folder is git-ignored and must never
be committed, because it can contain personal information.
Set JARVIS_DATA_DIR to store it somewhere else (e.g. a persistent
cloud disk).
"""

import copy
import json
import os
import time
import re
import sys
import threading
from datetime import datetime
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
MAX_HISTORY = 200          # conversation turns kept (permanent memory)
_MAX_HISTORY = MAX_HISTORY
MAX_HISTORY_USER_LEN = 1000
MAX_HISTORY_REPLY_LEN = 2000
MAX_LEARNED = 500
MAX_QUESTION_LEN = 300
MAX_ANSWER_LEN = 1000


def data_dir():
    override = os.environ.get("JARVIS_DATA_DIR")
    return Path(override) if override else _ROOT / "data"


# Kept for older code/tests that imported these names.
DATA_DIR = data_dir()
MEMORY_FILE = DATA_DIR / "user_memory.json"


def memory_file():
    return data_dir() / "user_memory.json"


def _empty():
    return {"facts": {}, "notes": [], "reminders": [], "history": [],
            "learned": [], "last_unknown": "", "last_learned": "",
            # Self-update proposals (core/proposals.py): pending ones
            # must survive restarts until Dulanjan approves/rejects.
            "proposals": [],
            # Kali agent jobs (core/kali.py): approval-gated queue
            # for Dulanjan's Kali computer in Sri Lanka.
            "kali_jobs": [], "kali_agent": {},
            # Stage 2 documents (core/documents.py): plain text
            # Dulanjan can download; permanent like history.
            "documents": [],
            # Stage 3 actions (core/actions.py): drafts Dulanjan
            # approves; JARVIS never publishes/sends itself.
            "actions": [],
            # Explicit reply-language choice ("English walin
            # kiyanna") and a reminder awaiting its subject.
            "preferences": {}, "pending_reminder": ""}


def _normalize(data):
    if not isinstance(data, dict):
        return _empty()
    empty = _empty()
    for key in empty:
        if not isinstance(data.get(key), type(empty[key])):
            data[key] = empty[key]
    return data


def _is_empty(data):
    return not (data.get("facts") or data.get("notes")
                or data.get("reminders") or data.get("learned")
                or data.get("history") or data.get("proposals")
                or data.get("kali_jobs")
                or data.get("documents")
                or data.get("actions")
                or data.get("preferences"))


def _load_file():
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
    return _normalize(data)


def _save_file(data):
    folder = data_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = memory_file()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    tmp.replace(path)  # atomic: a crash mid-write cannot corrupt memory


# --- permanent backend: Postgres when DATABASE_URL is set ---------------
# One row holds the whole memory JSON. Brain swaps never touch this,
# so facts/learned/notes/reminders survive model changes and restarts.

_CREATE_SQL = (
    "CREATE TABLE IF NOT EXISTS jarvis_memory ("
    "id INTEGER PRIMARY KEY, data TEXT NOT NULL, "
    "updated_at TIMESTAMPTZ NOT NULL DEFAULT now())"
)
_SELECT_SQL = "SELECT data FROM jarvis_memory WHERE id = 1"
_UPSERT_SQL = (
    "INSERT INTO jarvis_memory (id, data, updated_at) "
    "VALUES (1, %s, now()) "
    "ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data, "
    "updated_at = now()"
)

_db_warned = False


def database_url():
    url = os.environ.get("DATABASE_URL", "").strip()
    if url.startswith("postgres://"):  # Heroku-style alias
        url = "postgresql://" + url[len("postgres://"):]
    return url


# One shared connection for the whole process: opening a fresh
# Postgres connection (TLS + Neon wake-up) on every load/save was
# seconds of the reply delay Dulanjan saw 2026-12-26. The server
# is threaded, so guard it with a lock; on any error drop it and
# let the next call reconnect.
_conn = None
_conn_created_table = False
_conn_lock = threading.Lock()


def _connect():
    """Shared Postgres connection. Imported lazily so the offline
    core never needs the driver; only the cloud server has it."""
    global _conn, _conn_created_table
    if _conn is None or getattr(_conn, "closed", False):
        import psycopg  # noqa: F401  (in requirements-server.txt)
        _conn = psycopg.connect(database_url(), connect_timeout=5,
                                autocommit=True)
        _conn_created_table = False
    if not _conn_created_table:
        _conn.execute(_CREATE_SQL)
        _conn_created_table = True
    return _conn


def _drop_conn():
    global _conn, _conn_created_table
    try:
        if _conn is not None:
            _conn.close()
    except Exception:  # noqa: BLE001
        pass
    _conn = None
    _conn_created_table = False


def _warn_db(exc):
    global _db_warned
    if not _db_warned:
        print("JARVIS memory: database unreachable (%s); "
              "using local file, will retry on next save."
              % type(exc).__name__, file=sys.stderr)
        _db_warned = True


def _db_load():
    """Memory dict from the database, or None if the table is empty."""
    global _db_warned
    with _conn_lock:
        try:
            row = _connect().execute(_SELECT_SQL).fetchone()
        except Exception:
            _drop_conn()
            raise
    _db_warned = False
    if not row:
        return None
    raw = row[0]
    return _normalize(raw if isinstance(raw, dict) else json.loads(raw))


def _db_save(data):
    global _db_warned
    payload = json.dumps(data, ensure_ascii=False)
    with _conn_lock:
        try:
            _connect().execute(_UPSERT_SQL, (payload,))
        except Exception:
            _drop_conn()
            raise
    _db_warned = False


def backend_name():
    """'database (permanent)' or 'local file', for diagnose/status."""
    return "database (permanent)" if database_url() else "local file"


# In-process cache: every _load() used to open a fresh Postgres
# connection (TLS handshake to Neon) and a single chat turn loads
# memory many times (learned check, facts, history, save...).
# That was a big part of the reply delay Dulanjan saw 2026-12-26.
# Single-instance app, so caching the document for a few seconds
# is safe; _save() refreshes it immediately.
_CACHE_TTL = 300.0  # single instance; _save refreshes it
_cache = {"key": None, "at": 0.0, "data": None}
# ThreadingHTTPServer: chat, card-approve and WhatsApp threads share
# this one document. Serialize load/save and offer mutate() for
# atomic load-modify-save, so a stale whole-document save cannot
# resurrect a decided proposal back to pending (2027-01-02 bug).
_mutation_lock = threading.RLock()


def _cache_key():
    return (str(data_dir()), database_url())


def _load_locked():
    if not database_url():
        return _load_uncached()  # local file is already fast
    key = _cache_key()
    if _cache["key"] == key and _cache["data"] is not None and \
            time.monotonic() - _cache["at"] < _CACHE_TTL:
        return copy.deepcopy(_cache["data"])
    data = _load_uncached()
    _cache.update(key=key, at=time.monotonic(),
                  data=copy.deepcopy(data))
    return data


def _load():
    with _mutation_lock:
        return _load_locked()


def mutate(mutator):
    """Atomic load-modify-save. mutator(data) may return a value;
    return (value, saved_ok). Use for proposals/history so two
    threads can never overwrite each other's update."""
    with _mutation_lock:
        data = _load_locked()
        value = mutator(data)
        return value, _save_locked(data)


def _load_uncached():
    if database_url():
        try:
            data = _db_load()
        except Exception as exc:  # DB down/missing driver: never crash
            _warn_db(exc)
            return _load_file()
        if data is not None:
            return data
        # First run with a database: seed it from the local file so
        # nothing Dulanjan already taught JARVIS is lost.
        local = _load_file()
        if not _is_empty(local):
            try:
                _db_save(local)
            except Exception as exc:
                _warn_db(exc)
        return local
    return _load_file()


_PROPOSAL_RANK = {"pending": 0, "apply_failed": 1,
                  "approved_awaiting_token": 2, "rejected": 3,
                  "applied": 4}


def _merge_decided_proposals(data):
    """Never let a stale whole-document save undo a decision.

    A chat thread that loaded memory before Dulanjan tapped
    Approve could save afterwards and flip applied/approved back
    to pending. Decided proposals from the newest stored copy
    always win over a pending copy in the incoming document,
    and proposals are never dropped by a stale save."""
    try:
        if _cache["key"] == _cache_key() and _cache["data"]:
            latest = _cache["data"]
        elif database_url():
            latest = _db_load() or {}
        else:
            latest = _load_file()
    except Exception:  # noqa: BLE001 - merge must never break saving
        return data
    newest = {p.get("id"): p for p in latest.get("proposals", [])
              if isinstance(p, dict)}
    if not newest:
        return data
    merged = []
    seen = set()
    for proposal in data.get("proposals", []):
        if not isinstance(proposal, dict):
            continue
        pid = proposal.get("id")
        seen.add(pid)
        old = newest.get(pid)
        if old and _PROPOSAL_RANK.get(old.get("status"), 0) > \
                _PROPOSAL_RANK.get(proposal.get("status"), 0):
            merged.append(copy.deepcopy(old))
        else:
            merged.append(proposal)
    for pid, old in newest.items():
        # Only decided proposals are restored if a stale save
        # dropped them; a missing pending copy may be a legit
        # rename/replace and must not duplicate.
        if pid not in seen and _PROPOSAL_RANK.get(
                old.get("status"), 0) > 0:
            merged.append(copy.deepcopy(old))
    merged.sort(key=lambda p: p.get("id") or 0)
    data["proposals"] = merged
    return data


def _save(data):
    with _mutation_lock:
        return _save_locked(data)


def _save_locked(data):
    """Save; return False only if the permanent DB write failed."""
    data = _merge_decided_proposals(data)
    db_ok = True
    if database_url():
        try:
            _db_save(data)
        except Exception as exc:  # retry happens on the next save
            _warn_db(exc)
            db_ok = False
    try:
        _save_file(data)  # mirror/fallback; also the offline default
    except OSError:
        if not database_url():
            raise
        db_ok = False
    # Cache only after the write attempt, so it never claims a
    # decision is permanent when the database rejected it.
    _cache.update(key=_cache_key(), at=time.monotonic(),
                  data=copy.deepcopy(data))
    return db_ok


# --- facts ---------------------------------------------------------------
#
# The same fact can arrive under many labels: Dulanjan's words
# ("mage kamathima kama"), the API brain's remember_fact tool
# ("favorite food", "mage kamathima kama", "kamathima_kama"...),
# or an old parse bug (kamathima="kama pizza"). Live 2026-12-26:
# "mathaka thiyanna mage kamathima kama kottu" was saved by the
# brain tool under a non-canonical key, so the local recall
# "mage kamathima kama mokakda" said "danne na". Canonicalise on
# save, and recover legacy alias keys on recall/forget.

_FACT_ALIASES = {
    "kamathima kema": "kamathima kama",
    "kamathima food": "kamathima kama",
    "favorite food": "kamathima kama",
    "favourite food": "kamathima kama",
    "favorite kama": "kamathima kama",
    "favourite kama": "kamathima kama",
    "favorite kema": "kamathima kama",
    "favourite kema": "kamathima kama",
    "kamathima pata": "kamathima paata",
    "favorite color": "kamathima paata",
    "favorite colour": "kamathima paata",
    "favourite color": "kamathima paata",
    "favourite colour": "kamathima paata",
}

# Canonical facts whose legacy keys are recovered by scanning.
# (excluded tokens, candidate tokens besides the canonical words)
_LEGACY_FACTS = {
    "kamathima kama": (
        {"paata", "pata", "color", "colour", "bima", "drink",
         "welawa", "time"},
        {"kamathima", "kama", "kema", "food"},
    ),
    "kamathima paata": (
        {"kama", "kema", "food", "bima", "drink"},
        {"kamathima", "paata", "pata", "color", "colour"},
    ),
}


def _norm_fact_key(key):
    norm = re.sub(r"[_\-]+", " ", (key or "").strip().lower())
    norm = re.sub(r"[^\w\s\u0d80-\u0dff]", " ", norm)
    norm = re.sub(r"\s+", " ", norm).strip()
    # "mage/oyage/my/your/Dulanjan's kamathima kama eka" is the
    # same fact as "kamathima kama".
    norm = re.sub(
        r"^(?:mage|oyage|my|your|dulanjan|dulanjans)\s+", "",
        norm)
    norm = re.sub(r"\s+(?:eka|එක)$", "", norm).strip()
    return norm


def _canonical_fact_key(key):
    norm = _norm_fact_key(key)
    return _FACT_ALIASES.get(norm, norm)


# Public name for the brain tools (report the key actually saved).
canonical_fact_key = _canonical_fact_key


def _is_legacy_fact_key(canonical, fact_key):
    """True if a stored key is an old/alias form of `canonical`."""
    if canonical not in _LEGACY_FACTS:
        return False
    norm = _norm_fact_key(fact_key)
    if _FACT_ALIASES.get(norm, norm) == canonical:
        return True
    excluded, wanted = _LEGACY_FACTS[canonical]
    tokens = set(norm.split())
    if tokens & excluded:
        return False
    # Any key mentioning kamathima/kama (or paata) - e.g.
    # "kamathima", "kama", "dulanjan kamathima kama",
    # "kamathima kama eka", "favorite food".
    return bool(tokens & wanted)


def _clean_fact_value(canonical, value):
    """Strip label words a brain tool may repeat in the value.

    "oyage kamathima kama kottu" / "kama kottu" -> "kottu".
    """
    cleaned = (value or "").strip()
    if canonical in _LEGACY_FACTS:
        cleaned = re.sub(
            r"^(?:mage\s+|oyage\s+|my\s+|your\s+)?"
            r"(?:kamathima\s+(?:kama|kema|paata|pata)|"
            r"favorite\s+(?:food|color|colour)|"
            r"favourite\s+(?:food|color|colour)|"
            r"kama|kema|paata|pata|food)"
            r"(?:\s+eka)?(?:\s*(?:is|:|=))?\s+",
            "", cleaned, flags=re.IGNORECASE).strip()
    return cleaned or (value or "").strip()


def _legacy_value_matches(canonical, value):
    """Disambiguate a bare "kamathima" key by its value label.

    kamathima="paata nil" is the colour fact, not food;
    kamathima="kama kottu" is food, not colour.
    """
    if canonical not in _LEGACY_FACTS:
        return True
    excluded, _ = _LEGACY_FACTS[canonical]
    first = _norm_fact_key(value).split(" ", 1)[0]
    return first not in excluded


# The old value may not be in facts at all: live 2026-12-26 the
# brain answered "mathaka thiyanna mage kamathima kama kottu"
# in chat, so "kottu" survived only in learned/history/notes
# while facts stayed empty and recall said "danne na". Recover
# the value from those stores (newest mention wins) and promote
# it to a real fact. A forget() tombstone stops recovery from
# resurrecting a fact Dulanjan asked to forget; remember()
# clears the tombstone.
_FACT_LABEL_PATTERNS = {
    "kamathima kama": (
        r"(?:kamathima\s+(?:kama|kema)|"
        r"favou?rite\s+(?:food|kama|kema)|කැමතිම\s+කෑම)"),
    "kamathima paata": (
        r"(?:kamathima\s+(?:paata|pata)|"
        r"favou?rite\s+(?:colou?r|paata|pata)|කැමතිම\s+පාට)"),
}

_RECOVER_REJECT_FIRST = {
    "mokakda", "mokadda", "monawada", "monada", "kiyada",
    "kawadda", "kohomada", "danne", "therenne", "na", "naha",
    "epa", "waradi", "eka", "eke", "ekak", "what", "is",
}


def _clean_recovered_value(raw):
    """Value after a fact label, or None if it is not a value.

    "kottu." / "chicken kottu mathaka thiyanna" -> the food;
    "mokakda?" (the question itself) / "danne na" -> None.
    """
    value = re.split(r"[.!?;\n]", (raw or "").strip())[0]
    value = value.split(",")[0].strip(" \t:=\"'“”")
    value = re.sub(r"^(?:eka|එක|is|kiyanne|kiyana eka)\s+",
                   "", value, flags=re.IGNORECASE)
    # "... kiyala mama mathaka thiyagaththa" is confirmation
    # wording after the value, not part of it.
    value = re.split(r"\s+kiyala\b", value,
                     flags=re.IGNORECASE)[0]
    value = re.sub(
        r"\s+(?:mathaka\s+)?(?:thiyanna|thiyaganna|"
        r"thiyagaththa|thiyagena\s+innawa|please)\s*$",
        "", value, flags=re.IGNORECASE).strip()
    value = re.sub(r"\s+(?:eka|එක)$", "", value,
                   flags=re.IGNORECASE).strip()
    words = value.split()
    if not words or len(words) > 6 or len(value) > 60:
        return None
    if words[0].lower().strip(".,") in _RECOVER_REJECT_FIRST:
        return None
    if words[-1].lower() in ("nemei", "not", "na", "naha"):
        return None  # "kottu nemei" says what it is NOT
    if "danne na" in value.lower():
        return None
    return value


def _extract_fact_value(canonical, text):
    """'oyage kamathima kama kottu' -> 'kottu', else None."""
    pattern = _FACT_LABEL_PATTERNS.get(canonical)
    if not pattern or not text:
        return None
    for match in re.finditer(pattern, text, re.IGNORECASE):
        value = _clean_recovered_value(text[match.end():])
        if value:
            return value
    return None


def _recover_fact(data, canonical):
    """Newest value for `canonical` in learned/notes/history."""
    if canonical not in _FACT_LABEL_PATTERNS:
        return None
    forgotten = data.get("preferences", {}).get(
        "forgotten_facts", [])
    if canonical in forgotten:
        return None
    for item in reversed(data.get("learned", [])):
        if not isinstance(item, dict):
            continue
        value = _extract_fact_value(canonical, item.get("a", ""))
        if value:
            return value
        value = _extract_fact_value(canonical, item.get("q", ""))
        if value:
            return value
        # Taught as a question, answered with the bare value:
        # q="mage kamathima kama mokakda", a="kottu".
        if re.search(_FACT_LABEL_PATTERNS[canonical],
                     item.get("q", ""), re.IGNORECASE):
            value = _clean_recovered_value(item.get("a", ""))
            if value:
                return value
    for note in reversed(data.get("notes", [])):
        value = _extract_fact_value(canonical, str(note))
        if value:
            return value
    for turn in reversed(data.get("history", [])):
        if not isinstance(turn, dict):
            continue
        for side in ("jarvis", "user"):
            value = _extract_fact_value(
                canonical, turn.get(side, ""))
            if value:
                return value
    return None


def remember(key, value):
    data = _load()
    canonical = _canonical_fact_key(key)
    forgotten = data.get("preferences", {}).get(
        "forgotten_facts", [])
    if canonical in forgotten:
        data["preferences"]["forgotten_facts"] = [
            f for f in forgotten if f != canonical]
    if not canonical:
        canonical = key.strip().lower()
    # Drop legacy alias keys for this fact so a correction can
    # never be shadowed by the old corrupted entry.
    for fact_key in list(data["facts"]):
        if fact_key != canonical and _is_legacy_fact_key(
                canonical, fact_key) and _legacy_value_matches(
                canonical, data["facts"][fact_key]):
            del data["facts"][fact_key]
    data["facts"][canonical] = _clean_fact_value(canonical, value)
    _save(data)


def recall(key):
    data = _load()
    facts = data["facts"]
    canonical = _canonical_fact_key(key)
    if canonical in facts:
        return _clean_fact_value(canonical, facts[canonical])
    # Legacy stored forms: scan newest-last so the most recent
    # alias entry wins over an older corrupted one.
    if canonical in _LEGACY_FACTS:
        for fact_key in reversed(list(facts)):
            if _is_legacy_fact_key(canonical, fact_key) \
                    and _legacy_value_matches(
                        canonical, facts[fact_key]):
                return _clean_fact_value(
                    canonical, facts[fact_key])
    # Generic normalised match ("gym_time", "mage gym time").
    for fact_key, value in facts.items():
        if _norm_fact_key(fact_key) == canonical:
            return value
    # Not in facts at all: the value may survive only in a
    # taught answer, a note, or the chat history (the brain
    # confirmed it in chat without saving a fact). Recover and
    # promote it so the next recall is a plain fact lookup.
    recovered = _recover_fact(data, canonical)
    if recovered:
        remember(canonical, recovered)
        return recovered
    return None


def forget(key):
    data = _load()
    canonical = _canonical_fact_key(key)
    existed = False
    for fact_key in list(data["facts"]):
        if fact_key == canonical \
                or _norm_fact_key(fact_key) == canonical \
                or (_is_legacy_fact_key(canonical, fact_key)
                    and _legacy_value_matches(
                        canonical, data["facts"][fact_key])):
            del data["facts"][fact_key]
            existed = True
    if canonical in _FACT_LABEL_PATTERNS:
        # Tombstone: history/learned still mention the old
        # value, and recovery must not resurrect a forgotten
        # fact. remember() clears this.
        if _recover_fact(data, canonical):
            existed = True
        prefs = data.setdefault("preferences", {})
        forgotten = prefs.setdefault("forgotten_facts", [])
        if canonical not in forgotten:
            forgotten.append(canonical)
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


# --- learned Q&A (Dulanjan teaches JARVIS) -------------------------------
# Plain text only, never executed. Capped so memory cannot grow forever.

_STOPWORDS = {
    "eka", "eke", "ekak", "mata", "oya", "oyata", "mage", "mokakda",
    "mokadda", "kiyada", "kohomada", "kawadda", "monawada", "the", "a",
    "an", "is", "are", "what", "when", "where", "who", "how", "do",
    "does", "මොකක්ද", "කීයද", "කොහොමද", "එක", "මට", "ඔයාට",
}


def normalize(text):
    """Case/punctuation-insensitive form for matching questions."""
    cleaned = re.sub(r"[^\w\s\u0d80-\u0dff]", " ", (text or "").lower())
    return " ".join(cleaned.split())


def _tokens(text):
    return {w for w in normalize(text).split() if w not in _STOPWORDS}


def learn(question, answer):
    """Save a taught Q&A. Returns 'saved', 'updated' or 'full'."""
    question = (question or "").strip()[:MAX_QUESTION_LEN]
    answer = (answer or "").strip()[:MAX_ANSWER_LEN]
    if not question or not answer:
        return "empty"
    data = _load()
    key = normalize(question)
    for item in data["learned"]:
        if isinstance(item, dict) and normalize(item.get("q", "")) == key:
            item["q"] = question
            item["a"] = answer
            _save(data)
            return "updated"
    if len(data["learned"]) >= MAX_LEARNED:
        return "full"
    data["learned"].append(
        {"q": question, "a": answer,
         "added": datetime.now().isoformat(timespec="seconds")})
    _save(data)
    return "saved"


def _match_score(question, text):
    q_tokens, t_tokens = _tokens(question), _tokens(text)
    if not q_tokens or not t_tokens:
        return 0.0
    if normalize(question) == normalize(text):
        return 1.0
    overlap = len(q_tokens & t_tokens)
    # Most of the taught question's meaningful words must be present.
    return overlap / float(len(q_tokens))


def find_learned(text):
    """Best taught Q&A for `text` (exact or close variation), or None."""
    best, best_score = None, 0.0
    for item in _load()["learned"]:
        if not isinstance(item, dict):
            continue
        score = _match_score(item.get("q", ""), text)
        if score > best_score:
            best, best_score = item, score
    if best is not None and best_score >= 0.6:
        return dict(best)
    return None


def all_learned():
    return [dict(i) for i in _load()["learned"] if isinstance(i, dict)]


def forget_learned(question):
    data = _load()
    match = find_learned(question)
    if match is None:
        return None
    key = normalize(match.get("q", ""))
    data["learned"] = [
        i for i in data["learned"]
        if not (isinstance(i, dict) and normalize(i.get("q", "")) == key)]
    if normalize(data.get("last_learned", "")) == key:
        data["last_learned"] = ""
    _save(data)
    return match.get("q", "")


def set_last_unknown(question):
    data = _load()
    data["last_unknown"] = (question or "").strip()[:MAX_QUESTION_LEN]
    _save(data)


def last_unknown():
    return _load().get("last_unknown", "")


def set_last_learned(question):
    data = _load()
    data["last_learned"] = (question or "").strip()[:MAX_QUESTION_LEN]
    _save(data)


def last_learned():
    return _load().get("last_learned", "")


# --- history: permanent conversation memory ------------------------------
# Every user+JARVIS turn is saved here (thus in Postgres when
# DATABASE_URL is set), capped at MAX_HISTORY turns with each side
# truncated. This is what survives a brain swap: talk through the
# free API brain today, remove it later, and the rule/offline brain
# can still answer "api kalin katha kale mokakda?" from this history.
# JARVIS_HISTORY=off disables saving (privacy choice, loses recall).

def history_enabled():
    return os.environ.get("JARVIS_HISTORY", "on").strip().lower() not in {
        "off", "no", "0", "false",
    }


def _stamp():
    try:
        from core import clock
        return clock.now().isoformat(timespec="seconds")
    except Exception:  # noqa: BLE001 - a stamp must never break saving
        return datetime.now().isoformat(timespec="seconds")


def add_history(user_text, reply_text):
    if not history_enabled():
        return
    try:
        def _append(data):
            data["history"].append(
                {"at": _stamp(),
                 "user": (user_text or "")[:MAX_HISTORY_USER_LEN],
                 "jarvis": (reply_text or "")[:MAX_HISTORY_REPLY_LEN]})
            data["history"] = data["history"][-MAX_HISTORY:]
        mutate(_append)
    except OSError:
        pass  # history must never break a reply


def all_history(limit=None):
    """Saved turns, oldest first. `limit` keeps only the newest ones."""
    items = [dict(i) for i in _load()["history"] if isinstance(i, dict)]
    if limit is not None:
        items = items[-limit:] if limit > 0 else []
    return items


def clear_history():
    """Erase conversation history only. Facts/learned stay. Returns count."""
    data = _load()
    count = len(data["history"])
    data["history"] = []
    _save(data)
    return count


# --- preferences / pending reminder ---------------------------------------

def get_preference(key, default=""):
    return _load().get("preferences", {}).get(key, default)


def set_preference(key, value):
    data = _load()
    data.setdefault("preferences", {})[key] = value
    _save(data)


def set_pending_reminder(context=""):
    data = _load()
    data["pending_reminder"] = (context or "").strip()[:200]
    _save(data)


def pending_reminder():
    return _load().get("pending_reminder", "")


def clear_pending_reminder():
    if pending_reminder():
        set_pending_reminder("")
