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
    "janadhipathiya": "president",
    "agamathi": "prime minister",
    "agamathiya": "prime minister",
    "lankawe": "Sri Lanka",
    "lankawa": "Sri Lanka",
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
    "salli": "currency",
    "mudala": "currency",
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
    # Command words are not part of the topic: "Sri Lanka gana
    # hoyanna" must search "Sri Lanka", not "Sri Lanka hoyanna"
    # (which returned irrelevant pages in the interface test).
    "hoyanna", "hoyala", "search", "wisthara", "visthara",
    "balanna", "karanna", "gana", "gena", "mata", "kiyanne",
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
_ATTRIBUTES = ("capital", "president", "prime minister",
               "currency")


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
    cleaned = re.sub(r"\bSri Sri Lanka\b", "Sri Lanka",
                     cleaned, flags=re.IGNORECASE)
    for attribute in _ATTRIBUTES:
        if cleaned.lower().endswith(" " + attribute):
            subject = cleaned[:-(len(attribute) + 1)].strip()
            if subject:
                return "%s of %s" % (attribute, subject)
    return cleaned


_RELEVANCE_STOP = {
    "what", "who", "where", "when", "why", "how", "which", "the",
    "a", "an", "of", "in", "is", "are", "about", "tell", "me",
}


def _tokens(text):
    return [w for w in re.findall(r"[a-z0-9]+", (text or "").lower())
            if len(w) > 2 and w not in _RELEVANCE_STOP]


def is_relevant(query, result):
    """True only if the result is actually about the query.

    Interface-test bug: a search about Sri Lanka could surface an
    unrelated first hit and JARVIS repeated it as the answer.
    Proper-name tokens (capitalised in the query, e.g. both words
    of "Sri Lanka") must all appear in the answer/title/link;
    other queries need at least half their meaningful tokens.
    """
    if not result or not result.get("answer"):
        return False
    haystack = " ".join(str(result.get(k, "")) for k in
                        ("answer", "title", "link")).lower()
    haystack = re.sub(r"[^a-z0-9]+", " ", haystack)
    proper = [w.lower() for w in re.findall(r"[A-Za-z][a-z]+", query or "")
              if w[:1].isupper() and len(w) > 2]
    # The first word of a sentence is capitalised too; only trust
    # proper names when there are 2+ or the word is mid-query.
    words = (query or "").split()
    if len(proper) == 1 and words and words[0].lower() == proper[0]:
        proper = []
    if proper:
        return all(re.search(r"\b%s\b" % re.escape(w), haystack)
                   for w in proper)
    tokens = _tokens(query)
    if not tokens:
        return True
    hits = sum(1 for w in tokens
               if re.search(r"\b%s\b" % re.escape(w), haystack))
    return hits >= max(1, (len(tokens) + 1) // 2)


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
                candidate = {"answer": topic["Text"].strip(),
                             "link": (topic.get("FirstURL") or "")}
                if is_relevant(query, candidate):
                    answer = candidate["answer"]
                    link = candidate["link"]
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
            "action": "opensearch", "search": title, "limit": "5",
            "format": "json"})
        found = _fetch_json(url)
        titles = found[1] if isinstance(found, list) and len(found) > 1 \
            else []
        if not titles:
            return None
        chosen = None
        for candidate in titles:
            if is_relevant(title, {"answer": candidate,
                                   "title": candidate}):
                chosen = candidate
                break
        if chosen is None:
            return None  # closest titles are about something else
        data = _wiki_summary(chosen, wiki_lang)
    extract = (data.get("extract") or "").strip()
    if not extract or data.get("type") == "disambiguation":
        return None
    link = ""
    urls = data.get("content_urls") or {}
    desktop = urls.get("desktop") or {}
    link = desktop.get("page") or ""
    return {"answer": _shorten(extract), "source": "Wikipedia",
            "link": link, "title": data.get("title", "")}



_ROLE_RE = re.compile(
    r"^(president|prime minister) of (.+)$", re.IGNORECASE)


def _wikipedia_holder(role, place):
    """Current holder of an office, from the office article.

    "president of Sri Lanka" as a plain summary often never
    names the person. The article intro does ("The incumbent
    ... is X, since ..."), so fetch the intro extract and
    return the sentence that names the current holder.
    """
    title = "%s of %s" % (role.capitalize(), place)
    url = "https://en.wikipedia.org/w/api.php?" + \
        urllib.parse.urlencode({
            "action": "query", "prop": "extracts",
            "exintro": "1", "explaintext": "1",
            "titles": title, "format": "json"})
    data = _fetch_json(url)
    pages = ((data.get("query") or {}).get("pages") or {})
    extract = ""
    for page in pages.values():
        extract = (page.get("extract") or "").strip()
        if extract:
            break
    if not extract:
        return None
    sentences = re.split(r"(?<=[.!?])\s+", extract)
    chosen = None
    for sentence in sentences:
        low = sentence.lower()
        if role in low and ("incumbent" in low
                            or "current" in low):
            chosen = sentence.strip()
            break
    if chosen is None:
        for sentence in sentences:
            low = sentence.lower()
            if role in low and "since" in low:
                chosen = sentence.strip()
                break
    if not chosen:
        return None
    return {"answer": _shorten(chosen), "source": "Wikipedia",
            "link": "https://en.wikipedia.org/wiki/"
                    + urllib.parse.quote(title.replace(" ", "_")),
            "title": title}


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
    role_match = _ROLE_RE.match(cleaned)
    if role_match:
        # "Sri Lanka janadhipathi kawda" -> cleaned "president
        # of Sri Lanka": name the CURRENT holder from the
        # office article / a who-question, never a generic
        # summary that may not contain the name at all.
        role, place = role_match.group(1).lower(), \
            role_match.group(2).strip()
        attempts = [
            lambda: _wikipedia_holder(role, place),
            lambda: _duckduckgo(
                "who is the %s of %s" % (role, place)),
            lambda: _wikipedia(cleaned, "en"),
        ]
        for attempt in attempts:
            try:
                result = attempt()
            except Exception:
                result = None
            if result and result.get("answer") and \
                    is_relevant(cleaned, result):
                return result
        return None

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
        if result and result.get("answer") and \
                is_relevant(cleaned, result):
            return result
    return None
