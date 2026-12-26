"""Internet search for JARVIS - free, keyless, optional.

Dulanjan asked JARVIS to look things up on the internet, while
keeping the learning feature: taught answers still win, search is
only for explicit "hoyanna:" commands and unknown questions.

Sources (no API key, urllib only):
- DuckDuckGo Instant Answer API (api.duckduckgo.com)
- Wikipedia REST summary (si.wikipedia.org / en.wikipedia.org)

Privacy: only the question text is sent to those sources. Nothing
else - no memory, no notes, no token. Set JARVIS_SEARCH=off to
disable search completely; JARVIS then works fully offline again.
Every failure (offline, timeout, no result) returns None so the
caller can fall back to the teach-me flow. Search never crashes.
"""

import json
import os
import re
import urllib.parse
import urllib.request

from core import language

_TIMEOUT = 3.0  # was 5s x up to 3 sources = long stalls
_USER_AGENT = "JARVIS-Assistant/1.0 (personal assistant; contact: local)"
_MAX_ANSWER = 500

# Singlish words worth translating so English sources can answer.
_TRANSLATE = {
    "aganuwara": "capital",
    "janadhipathi": "president",
    "agamathi": "prime minister",
    "rataka": "country",
    "rata": "country",
    "nagaraya": "city",
    "kawda": "who",
    "kawuda": "who",
    "mokakda": "what",
    "mokadda": "what",
    "koheda": "where",
    "kawadda": "when",
    "ai": "why",
}
# Question filler that only confuses title lookups. Singlish verbs /
# pronouns must go too: "Dubai thiyenne koheda?" -> "Dubai" (keeping
# "thiyenne" made the lookup "Dubai thiyenne", which found nothing).
_FILLER = {
    "mata", "kiyanne", "kiyanna", "puluwanda", "danne", "gana",
    "eka", "eke", "me", "ara", "please", "tell", "me", "about",
    "dan", "oya", "oyage", "oyata", "mama", "mage",
    "inna", "inne", "innawa", "innawada", "hitiya",
    "thiyenne", "thiyenawa", "thiyenawada", "thiyanawa", "thiyana",
    "kohe", "koheda", "wala", "walin", "gena", "saha",
    "kiyada", "keeyada", "kohomada", "monawada", "mona",
}


def enabled():
    """Search is on unless JARVIS_SEARCH=off (or 0/no/false)."""
    return os.environ.get("JARVIS_SEARCH", "on").strip().lower() \
        not in ("off", "0", "no", "false")


def _fetch_json(url):
    request = urllib.request.Request(
        url, headers={"User-Agent": _USER_AGENT,
                      "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=_TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8", "replace"))


def _shorten(text):
    text = re.sub(r"\s+", " ", (text or "")).strip()
    if len(text) <= _MAX_ANSWER:
        return text
    cut = text[:_MAX_ANSWER]
    dot = cut.rfind(". ")
    if dot > 200:
        return cut[:dot + 1]
    return cut.rsplit(" ", 1)[0] + "..."


_QUESTION = {"what", "who", "where", "when", "why", "how", "which",
             "is", "are", "the", "a", "an", "of"}
# "Sri Lanka aganuwara" -> "capital of Sri Lanka" (sources like that).
_ATTRIBUTES = ("capital", "president", "prime minister")


def clean_query(query):
    """Trim question filler; translate a few Singlish words."""
    words = []
    for word in re.findall(r"[^\s?.!,]+", query or ""):
        lower = word.lower()
        if lower in _FILLER:
            continue
        words.append(_TRANSLATE.get(lower, word))
    words = [w for w in words if w.lower() not in _QUESTION]
    cleaned = " ".join(words).strip()
    for attribute in _ATTRIBUTES:
        if cleaned.lower().endswith(" " + attribute):
            subject = cleaned[:-(len(attribute) + 1)].strip()
            if subject:
                return "%s of %s" % (attribute, subject)
    return cleaned


def _duckduckgo(query):
    url = "https://api.duckduckgo.com/?" + urllib.parse.urlencode({
        "q": query, "format": "json", "no_html": "1",
        "skip_disambig": "1"})
    data = _fetch_json(url)
    answer = (data.get("AbstractText") or data.get("Answer")
              or data.get("Definition") or "").strip()
    link = (data.get("AbstractURL") or data.get("DefinitionURL")
            or "").strip()
    if not answer:
        for topic in data.get("RelatedTopics") or []:
            if isinstance(topic, dict) and topic.get("Text"):
                answer = topic["Text"].strip()
                link = (topic.get("FirstURL") or "").strip()
                break
    if not answer:
        return None
    source = (data.get("AbstractSource") or "DuckDuckGo").strip()
    return {"answer": _shorten(answer), "source": source, "link": link}


def _wiki_summary(title, wiki_lang):
    url = "https://%s.wikipedia.org/api/rest_v1/page/summary/%s" % (
        wiki_lang, urllib.parse.quote(title.replace(" ", "_")))
    return _fetch_json(url)


def _wikipedia(query, wiki_lang):
    title = query.strip()
    if not title:
        return None
    try:
        data = _wiki_summary(title, wiki_lang)
    except Exception:
        # No exact article: ask Wikipedia for the closest title.
        url = "https://%s.wikipedia.org/w/api.php?" % wiki_lang
        url += urllib.parse.urlencode({
            "action": "opensearch", "search": title, "limit": "1",
            "format": "json"})
        found = _fetch_json(url)
        titles = found[1] if isinstance(found, list) and len(found) > 1 \
            else []
        if not titles:
            return None
        data = _wiki_summary(titles[0], wiki_lang)
    extract = (data.get("extract") or "").strip()
    if not extract or data.get("type") == "disambiguation":
        return None
    link = ""
    urls = data.get("content_urls") or {}
    desktop = urls.get("desktop") or {}
    link = desktop.get("page") or ""
    return {"answer": _shorten(extract), "source": "Wikipedia",
            "link": link}


def search(query, lang=None):
    """Look up `query`; return {answer, source, link} or None.

    Language order: Sinhala script tries si.wikipedia first;
    Singlish tries DuckDuckGo, then en.wikipedia, then si.wikipedia;
    English tries DuckDuckGo, then en.wikipedia.
    """
    if not enabled():
        return None
    query = (query or "").strip()
    if not query:
        return None
    lang = lang or language.detect(query)
    cleaned = clean_query(query) or query

    if lang == language.SINHALA:
        attempts = [
            lambda: _wikipedia(query, "si"),
            lambda: _duckduckgo(query),
            lambda: _wikipedia(cleaned, "en"),
        ]
    elif lang == language.SINGLISH:
        attempts = [
            lambda: _duckduckgo(cleaned),
            lambda: _wikipedia(cleaned, "en"),
            lambda: _wikipedia(query, "si"),
        ]
    else:
        attempts = [
            lambda: _duckduckgo(query),
            lambda: _wikipedia(cleaned, "en"),
        ]
    for attempt in attempts:
        try:
            result = attempt()
        except Exception:
            result = None  # offline / timeout / bad reply: try next
        if result and result.get("answer"):
            return result
    return None
