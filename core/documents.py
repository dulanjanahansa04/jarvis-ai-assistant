"""Stage 2 documents - JARVIS writes files Dulanjan can download.

Dulanjan approved 2026-12-26: notes, lists and documents JARVIS
creates must not vanish into chat. A document is plain text stored
in the same permanent memory document as facts/history/proposals
(Postgres when DATABASE_URL is set, local file otherwise), so it
survives cloud restarts and brain/model swaps.

Safety boundary (Stage 2): plain text only, capped count/size, and
there is deliberately NO delete tool - removing documents is a
later decision for Dulanjan, never something the brain does alone.
Download is token-authenticated like chat (server.py), and the web
page saves .txt/.md through a blob so the token never goes in a URL.
"""

import re
from datetime import datetime, timezone

from core import language, memory

MAX_DOCUMENTS = 100
MAX_TITLE_LEN = 120
MAX_CONTENT_LEN = 20000

_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class DocumentError(Exception):
    """Invalid document; message is safe to show Dulanjan."""


def _stamp():
    try:
        from core import clock
        return clock.now().isoformat(timespec="seconds")
    except Exception:  # noqa: BLE001
        return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _unescape_literal(text):
    """Brain tool content sometimes arrives with literal \\n\\n
    instead of real line breaks (interface test: document showed
    "Day 1\\n\\nChest"). Turn escaped breaks/tabs into real ones.
    A backslash before n/r/t in a plain document is that escape,
    not content Dulanjan wants to read."""
    if "\\" not in text:
        return text
    return (text.replace("\\r\\n", "\n").replace("\\n", "\n")
            .replace("\\r", "\n").replace("\\t", "\t"))


def _clean_text(value, cap):
    text = _CONTROL_RE.sub("", str(value or ""))
    text = _unescape_literal(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()[:cap]


def _documents(data):
    return data.setdefault("documents", [])


def create_document(title, content):
    """Store a new plain-text document; return it (verified saved)."""
    title = _clean_text(title, MAX_TITLE_LEN).replace("\n", " ")
    content = _clean_text(content, MAX_CONTENT_LEN)
    if not title:
        raise DocumentError("Document ekata title ekak one.")
    if not content:
        raise DocumentError("Document eke content ekak na.")
    data = memory._load()
    docs = _documents(data)
    if len(docs) >= MAX_DOCUMENTS:
        raise DocumentError(
            "Documents godak wadi (max %d). Aluth ekak hadanna "
            "kalin parana ewa gana Dulanjan ta kiyanna." % MAX_DOCUMENTS)
    new_id = max([d.get("id", 0) for d in docs
                  if isinstance(d, dict)] + [0]) + 1
    stamp = _stamp()
    doc = {"id": new_id, "title": title, "content": content,
           "created": stamp, "updated": stamp}
    docs.append(doc)
    memory._save(data)
    stored = get_document(new_id)
    if stored is None:
        raise DocumentError("Document eka save une na. Ayeth try karanna.")
    return stored


def all_documents():
    return [dict(d) for d in memory._load().get("documents", [])
            if isinstance(d, dict)]


def get_document(doc_id):
    for doc in all_documents():
        if doc.get("id") == doc_id:
            return doc
    return None


def append_document(doc_id, text):
    """Append plain text to a document; total stays capped."""
    text = _clean_text(text, MAX_CONTENT_LEN)
    if not text:
        raise DocumentError("Append karanna text ekak na.")
    data = memory._load()
    for doc in _documents(data):
        if isinstance(doc, dict) and doc.get("id") == doc_id:
            combined = (_unescape_literal(doc.get("content", ""))
                        + "\n\n" + text)
            if len(combined) > MAX_CONTENT_LEN:
                raise DocumentError(
                    "Document eka godak loku wenawa (max %d chars). "
                    "Aluth document ekak hadanna." % MAX_CONTENT_LEN)
            doc["content"] = combined
            doc["updated"] = _stamp()
            memory._save(data)
            return get_document(doc_id)
    raise DocumentError("E ankaye document ekak na.")


def public_view(doc, with_content=False):
    view = {"id": doc.get("id"), "title": doc.get("title", ""),
            "chars": len(_unescape_literal(doc.get("content", ""))),
            "created": doc.get("created", ""),
            "updated": doc.get("updated", "")}
    if with_content:
        view["content"] = _unescape_literal(doc.get("content", ""))
    return view


def filename(doc, ext="txt"):
    """Safe download filename from the title (no path tricks)."""
    ext = "md" if str(ext).lower() == "md" else "txt"
    base = re.sub(r"[^A-Za-z0-9 _-]+", "", doc.get("title", ""))
    base = re.sub(r"\s+", "-", base.strip()).strip("-_")[:60]
    return "%s.%s" % (base or "jarvis-document-%s" % doc.get("id"), ext)


def list_text(lang=language.SINGLISH):
    docs = all_documents()
    def pick(si, singlish, en):
        return language.pick(lang, si, singlish, en)
    if not docs:
        return pick(
            "තවම documents නැහැ. Document එකක් හදන්න කියන්න, "
            "මම හදලා download කරන්න දෙන්නම්.",
            "Thama documents na. Document ekak hadanna kiyanna, "
            "mama hadala download karanna dennam.",
            "No documents yet. Ask me to create one and I'll "
            "make it downloadable.")
    lines = [pick("Documents:", "Documents:", "Documents:")]
    for doc in docs[-20:]:
        lines.append("#%d %s (%d chars, %s)" % (
            doc.get("id"), doc.get("title", ""),
            len(_unescape_literal(doc.get("content", ""))),
            str(doc.get("updated", ""))[:10]))
    lines.append(pick(
        "'document <අංකය> බලන්න' කියලා එකක් බලන්න, නැත්නම් "
        "යට cards වලින් අංකය බලලා download කරන්න.",
        "'document <ankaya> balanna' kiyala ekak balanna, "
        "nathnam yata cards walin ankaya balala download karanna.",
        "Say 'document <number> balanna' to read one, or "
        "download it from its numbered card below."))
    return "\n".join(lines)


def read_text(doc, lang=language.SINGLISH):
    def pick(si, singlish, en):
        return language.pick(lang, si, singlish, en)
    return pick(
        "Document #%d: %s\n\n%s\n\nDownload කරන්න යට card එකේ "
        ".txt / .md button එක ඔබන්න." % (
            doc.get("id"), doc.get("title", ""), _unescape_literal(doc.get("content", ""))),
        "Document #%d: %s\n\n%s\n\nDownload karanna yata card eke "
        ".txt / .md button eka obanna." % (
            doc.get("id"), doc.get("title", ""), _unescape_literal(doc.get("content", ""))),
        "Document #%d: %s\n\n%s\n\nUse the .txt / .md button on "
        "the card below to download it." % (
            doc.get("id"), doc.get("title", ""), _unescape_literal(doc.get("content", ""))))
