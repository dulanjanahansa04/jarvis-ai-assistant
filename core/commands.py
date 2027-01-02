"""Command handling for JARVIS - Sinhala, Singlish and English.

Language lock: the reply language mirrors the user's language
(core/language.py). Commands work in all three, e.g. time / welawa /
වෙලාව. Basic commands work without internet when JARVIS runs
locally; search/weather/photo reading/the API brain need internet.
"""

import re
import socket
from datetime import timedelta
import webbrowser

from core import (brain, clock, health, language, memory, model,
                  actions, documents, kali, proposals, search,
                  version, weather, wifi, sim_tracker, tor_browser)

SITES = {
    "google": "https://www.google.com",
    "youtube": "https://www.youtube.com",
    "github": "https://github.com",
}

HELP = {
    language.SINHALA: """මට කරන්න පුළුවන් දේවල්:
  උදව්                     - මේ ලැයිස්තුව
  වෙලාව                    - දැන් වෙලාව
  දිනය                     - අද දිනය
  මගේ <දෙය> <අගය> මතක තියන්න - දෙයක් මතක තබා ගන්න
  මගේ <දෙය> මොකක්ද        - මතක තබා ගත් දෙය අහන්න
  මතක                     - මතක තබා ගත් සියල්ල
  ඉගෙන ගන්න: ප්‍රශ්නය = පිළිතුර - මට අලුත් දෙයක් උගන්නන්න
  පිළිතුර: <පිළිතුර>        - අන්තිම ප්‍රශ්නයට උගන්නන්න
  ඉගෙන ගත් දේවල්          - උගන්නපු දේවල් බලන්න
  ඉගෙන ගත් එක අමතක කරන්න: <ප්‍රශ්නය> - උගන්නපු එකක් අමතක කරන්න
  හොයන්න: <දෙය>           - internet එකෙන් හොයලා කියන්න
  tor status               - Tor වැඩ කරනවද බලන්න
  tor: <link එක>          - page එකක් (.onion වුණත්) Tor හරහා කියවන්න
  tor search: <දෙය>       - Tor හරහා search කරන්න
  history බලන්න           - කලින් කතා කරපු දේවල් බලන්න
  history මකන්න           - කතා history එක මකන්න
  proposals බලන්න         - code proposals බලන්න
  proposal <අංකය> allow karanna - proposal එක approve කරන්න
  proposal <අංකය> epa     - proposal එක reject කරන්න
  kali jobs බලන්න         - Kali agent එකයි jobs ටිකයි බලන්න
  kali job <අංකය> allow karanna - Kali job එක approve කරන්න
  kali job <අංකය> epa     - Kali job එක reject කරන්න
  + button එකෙන් photo එකක් දාන්න - photo එක කියවලා විස්තර කියන්න
  documents බලන්න          - හදපු documents බලන්න
  document <අංකය> බලන්න   - document එකක් බලන්න/download කරන්න
  actions බලන්න            - draft කරපු posts/messages බලන්න
  action <අංකය> allow karanna - draft එක approve කරන්න (publish වෙන්නේ නැහැ)
  action <අංකය> epa        - draft එක reject කරන්න
  සටහන <text>             - සටහනක් දාන්න
  සටහන්                    - සටහන් බලන්න
  මතක් කරන්න <text>       - reminder එකක් දාන්න
  reminders                - reminders බලන්න
  reminder <අංකය> ඉවරයි   - reminder එක ඉවර කරන්න
  status                   - internet තියෙනවද බලන්න
  diagnose                 - මගේ health check එක
  model                    - AI model එකේ විස්තර
  version                  - මගේ version එකයි අන්තිම update එකයි
  privacy                  - ඔබේ දේවල් ආරක්ෂා වෙන විදිහ
  exit                     - නවත්තන්න
වෙලාව, මතක, සටහන්, reminders වගේ basic දේවල් internet නැතුවත් වැඩ කරනවා (JARVIS computer එකේ run වෙනවා නම්). Search, weather, photo කියවීම සහ AI brain එකට internet ඕනේ. Cloud එකෙන් මාව ගන්නත් internet ඕනේ.""",
    language.SINGLISH: """Mata karanna puluwan dewal:
  udaw                     - me list eka
  welawa                   - dan welawa
  dinaya                   - ada dinaya
  mage <deya> <agaya> mathaka thiyanna - deyak mathaka thiyaganna
  mage <deya> mokakda      - mathaka thiyagath deya ahanna
  mathaka                  - mathaka thiyagath siyalla
  igena ganna: prashnaya = uththare - mata aluth deyak ugannanna
  uththare: <uththare>     - anthima prashneta ugannanna
  igena gath dewal         - ugannapu dewal balanna
  igena gath eka amathaka karanna: <prashnaya> - ugannapu ekak amathaka karanna
  hoyanna: <deya>          - internet eken hoyala kiyanna
  tor status               - Tor wada karanawada balanna
  tor: <link eka>          - page ekak (.onion unath) Tor haraha kiyawanna
  tor search: <deya>       - Tor haraha search karanna
  history balanna          - kalin katha karapu dewal balanna
  history makanna          - katha history eka makanna
  proposals balanna        - code proposals balanna
  proposal <ankaya> allow karanna - proposal eka approve karanna
  proposal <ankaya> epa    - proposal eka reject karanna
  kali jobs balanna        - Kali agent ekai jobs tikai balanna
  kali job <ankaya> allow karanna - Kali job eka approve karanna
  kali job <ankaya> epa    - Kali job eka reject karanna
  + button eken photo ekak danna - photo eka kiyawala wisthara kiyanna
  documents balanna        - hadapu documents balanna
  document <ankaya> balanna - document ekak balanna/download karanna
  actions balanna          - draft karapu posts/messages balanna
  action <ankaya> allow karanna - draft eka approve karanna (publish wenne na)
  action <ankaya> epa      - draft eka reject karanna
  satahana <text>          - satahanak danna
  satahan                  - satahan balanna
  mathak karanna <text>    - reminder ekak danna
  reminders                - reminders balanna
  reminder <ankaya> iwarai - reminder eka iwara karanna
  status                   - internet thiyenawada balanna
  diagnose                 - mage health check eka
  model                    - AI model eke wisthara
  version                  - mage version ekai anthima update ekai
  privacy                  - oyage dewal araksha wena widiya
  exit                     - nawaththanna
Welawa, mathaka, satahan, reminders wage basic dewal internet nathuwath wada karanawa (JARVIS computer eke run wenawa nam). Search, weather, photo kiyawima saha AI brain ekata internet one. Cloud eken mawa gannath internet one.""",
    language.ENGLISH: """Commands:
  help                     - show this help
  time                     - current time
  date                     - today's date
  remember my <key> is <value>  - save a fact
  what is my <key>         - recall a saved fact
  facts                    - show everything I remember
  learn: question = answer - teach me something new
  answer: <answer>         - teach the last question
  learned                  - show what you taught me
  forget learned: <question> - forget a taught answer
  note <text>              - save a note
  notes                    - show saved notes
  remind me <text>         - add a reminder
  reminders                - show reminders
  reminder <number> done   - finish a reminder
  open <site>              - open google / youtube / github (internet)
  search: <thing>          - look it up on the internet and tell you
  tor status               - check Tor is working
  tor: <link>              - read a page (even .onion) through Tor
  tor search: <thing>      - search through Tor
  history                  - see our past conversation
  clear history            - erase conversation history
  proposals                - see code proposals awaiting approval
  proposal <number> allow karanna - approve a proposal
  proposal <number> epa    - reject a proposal
  kali jobs                - Kali agent status and jobs
  kali job <number> allow karanna - approve a Kali job
  kali job <number> epa    - reject a Kali job
  + button, upload a photo - I describe/read it
  documents                - see saved documents
  document <number>        - read/download a document
  actions                  - see drafted posts/messages/emails
  action <number> allow karanna - approve a draft (not published)
  action <number> epa      - reject a draft
  status                   - check if internet is available
  diagnose                 - self-check and safe auto-repair
  model                    - which AI model is plugged in
  version                  - my version and last update
  privacy                  - how your data is protected
  exit                     - quit
Basic commands (time, memory, notes, reminders) work without internet when JARVIS runs on a computer. Search, weather, photo reading and the AI brain need internet, and reaching the cloud JARVIS needs internet too.""",
}

_DAYS_SI = ["සඳුදා", "අඟහරුවාදා", "බදාදා", "බ්‍රහස්පතින්දා",
            "සිකුරාදා", "සෙනසුරාදා", "ඉරිදා"]
_DAYS_SINGLISH = ["Sanduda", "Angaharuwada", "Badada", "Brahaspathinda",
                  "Sikurada", "Senasurada", "Irida"]


def is_online(timeout=2.0):
    """Best-effort internet check. JARVIS works offline either way."""
    try:
        with socket.create_connection(("8.8.8.8", 53), timeout=timeout):
            return True
    except OSError:
        return False


def _time_reply(lang):
    # Dubai time by default (JARVIS_TZ), not the server's UTC.
    now = clock.now()
    shown = now.strftime("%I:%M %p").lstrip("0")
    return language.pick(
        lang,
        "දැන් වෙලාව %s වල %s." % (clock.place(lang), shown),
        "Dan welawa %s wala %s." % (clock.place(lang), shown),
        "The time is %s in %s." % (shown, clock.place(lang)))


def _place_time_reply(lang):
    """'E kohe welawada?' - which place's time is that?"""
    now = clock.now()
    shown = now.strftime("%I:%M %p").lstrip("0")
    return language.pick(
        lang,
        "මේ %s වෙලාව. දැන් %s වල %s."
        % (clock.place(lang), clock.place(lang), shown),
        "Me %s welawa. Dan %s wala %s."
        % (clock.place(lang), clock.place(lang), shown),
        "That's %s time. The time is %s in %s."
        % (clock.place(lang), shown, clock.place(lang)))


def _date_reply(lang, offset_days=0):
    now = clock.now() + timedelta(days=offset_days)
    if offset_days == 1:
        if lang == language.SINHALA:
            return "හෙට %s වල %s, %s." % (clock.place(lang),
                                         _DAYS_SI[now.weekday()],
                                         now.strftime("%Y-%m-%d"))
        if lang == language.SINGLISH:
            return "Heta %s wala %s, %s." % (clock.place(lang),
                                              _DAYS_SINGLISH[now.weekday()],
                                              now.strftime("%Y-%m-%d"))
        return "Tomorrow in %s is %s." % (
            clock.place(lang), now.strftime("%A, %d %B %Y"))
    if lang == language.SINHALA:
        return "අද %s වල %s, %s." % (clock.place(lang),
                                     _DAYS_SI[now.weekday()],
                                     now.strftime("%Y-%m-%d"))
    if lang == language.SINGLISH:
        return "Ada %s wala %s, %s." % (clock.place(lang),
                                        _DAYS_SINGLISH[now.weekday()],
                                        now.strftime("%Y-%m-%d"))
    return "Today in %s is %s." % (
        clock.place(lang), now.strftime("%A, %d %B %Y"))


def _fact_lookup(key):
    """Recall a saved fact, tolerating 'eka' and extra words.

    Live bug 2026-12-26: "mage gym time eka kawadda?" answered
    today's date - the recall pattern only knew "mokakda", so the
    fuzzy date intent ("kawadda") hijacked it, and the key carried
    a trailing "eka" the saved fact ("gym time") does not have.
    Returns (display_key, value_or_None).
    """
    cleaned = (key or "").strip().strip(".!?…").strip()
    cleaned = re.sub(r"\s+(?:eka|එක)$", "", cleaned,
                     flags=re.IGNORECASE).strip()
    # Same fact, other words: "kamathima kema" / "favorite food"
    # must find the fact saved as "kamathima kama".
    _ALIASES = {
        "kamathima kema": "kamathima kama",
        "favorite food": "kamathima kama",
        "favourite food": "kamathima kama",
        "favorite colour": "kamathima paata",
        "favorite color": "kamathima paata",
        "kamathima pata": "kamathima paata",
    }
    display = cleaned
    cleaned = _ALIASES.get(cleaned.lower(), cleaned)
    value = memory.recall(cleaned)
    if value is not None and display.lower() != cleaned.lower():
        return display, value
    if value is None and " " in cleaned:
        # Legacy parse bug: "mage kamathima kama pizza mathaka
        # thiyanna" was saved as kamathima="kama pizza". Recover
        # the real value instead of saying "danne na".
        first, rest = cleaned.split(" ", 1)
        legacy = memory.recall(first)
        if legacy and legacy.lower().startswith(rest.lower() + " "):
            return cleaned, legacy[len(rest) + 1:].strip()
    if value is None and cleaned.lower() in ("name", "nama"):
        value = memory.recall(
            "nama" if cleaned.lower() == "name" else "name")
    if value is not None:
        return cleaned, value
    facts = memory.all_facts()
    lower = cleaned.lower()
    # "gym time eka" / "ada gym time" -> saved "gym time".
    for fact_key in sorted(facts, key=len, reverse=True):
        if fact_key and (lower == fact_key
                         or lower.endswith(" " + fact_key)
                         or fact_key in lower):
            return fact_key, facts[fact_key]
    words = set(re.findall(r"[a-z0-9]+", lower))
    for fact_key in sorted(facts, key=len, reverse=True):
        fact_words = set(re.findall(r"[a-z0-9]+", fact_key))
        if fact_words and fact_words <= words:
            return fact_key, facts[fact_key]
    if lower in ("name", "nama"):
        # JARVIS is Dulanjan's own assistant: his name is known
        # even before he teaches it as a fact (interface test
        # 2026-12-26: "mage nama mokakda" -> "danne na").
        return cleaned, "Dulanjan"
    return cleaned, None


_WEATHER_FILLER = {
    "mata", "kiyanna", "kiyanne", "puluwanda", "ada", "dan",
    "heta", "please", "tell", "me", "what", "is", "the", "mage", "gama", "gedara",
    "how", "in", "at", "eka", "eke", "kalin", "wage", "nemei",
}


def _weather_city(text, lower):
    """City for a weather question, or None if not one.

    "Dubai wala ada weather eka kohomada?" -> "Dubai". A weather
    FEATURE request ("weather tool ekak hadanna") is not a
    weather question and returns None. No place named -> the
    default city (Dubai, where Dulanjan is).
    """
    if any(w in lower for w in ("tool", "hadanna", "hadala",
                                 "add karanna", "proposal",
                                 "feature")):
        return None
    # "heta weather nemei, heta plan eka kiyanna" - he explicitly
    # said NOT weather; the keyword must not hijack the request.
    if re.search(r"\b(weather|kalagunaya)\b[^?]*\b(nemei|epa|not)\b|"
                 r"\b(nemei|not)\b[^?]*\b(weather|kalagunaya)\b|"
                 r"කාලගුණ[^?]*නෙවෙයි", lower):
        return None
    if not any(w in lower for w in ("weather", "kalagunaya",
                                     "කාලගුණ", "wassa wadinawa",
                                     "wassa wadina", "වැස්ස",
                                     "rasne", "temperature")):
        return None
    # "Colombo wala wassa wadinawada" / "Dubai wala temperature
    # eka kiyada" - city before wala, no weather word after it.
    match = re.search(r"^([A-Za-z][A-Za-z .'-]*?)\s+wala\b",
                      text, re.IGNORECASE)
    if match and any(w in lower for w in ("wassa", "rasne",
                                           "temperature")):
        words = [w for w in match.group(1).strip().split()
                 if w.lower() not in _WEATHER_FILLER]
        if words and " ".join(words).lower() not in (
                "mage gama", "mage gedara"):
            return " ".join(words[-3:])
        return weather.default_city()
    match = re.search(
        r"([A-Za-z][A-Za-z .'-]*?)\s+wala\b[^?]*"
        r"(?:weather|kalagunaya)", text, re.IGNORECASE)
    if not match:
        match = re.search(
            r"(?:weather|kalagunaya)(?:\s+eka)?\s+"
            r"([A-Za-z][A-Za-z .'-]*?)\s+wala\b",
            text, re.IGNORECASE)
    if not match:
        match = re.search(
            r"weather[^?]*\b(?:in|at)\s+"
            r"([A-Za-z][A-Za-z .'-]*?)(?:\s+today|\?|$)",
            text, re.IGNORECASE)
    if not match:
        # "Colombo weather eka kohomada" - city right before weather.
        match = re.search(
            r"^([A-Za-z][A-Za-z .'-]*?)\s+(?:weather|kalagunaya)\b",
            text, re.IGNORECASE)
    if match:
        words = [w for w in match.group(1).strip().split()
                 if w.lower() not in _WEATHER_FILLER]
        # Drop leading filler phrases, keep the place itself
        # (multi-word places like "Nuwara Eliya" survive).
        while words and words[0].lower() in _WEATHER_FILLER:
            words.pop(0)
        if words:
            return " ".join(words[-3:])
    return weather.default_city()


def _num(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return str(int(round(number)))


_CONDITION_SINGLISH = {
    "clear sky": "ahasa pahadili", "clear": "ahasa pahadili",
    "sunny": "awwa thiyenawa", "mainly clear": "godak durata pahadili",
    "partly cloudy": "tikak walaakul", "cloudy": "walaakul",
    "overcast": "walaakul pirila", "fog": "meeduma",
    "mist": "meeduma", "light drizzle": "podi podi wassa",
    "drizzle": "podi wassa", "heavy drizzle": "thada podi wassa",
    "light rain": "podi wassak", "rain": "wassa",
    "heavy rain": "thada wassa",
    "light rain showers": "podi wassa wahinawa",
    "rain showers": "wassa wahinawa",
    "heavy rain showers": "thada wassa wahinawa",
    "thunderstorm": "guguranawa, wassa",
    "patchy rain nearby": "thanin thana wassa",
    "patchy rain possible": "thanin thana wassa enna puluwan",
}
_CONDITION_SINHALA = {
    "clear sky": "අහස පැහැදිලියි", "clear": "අහස පැහැදිලියි",
    "sunny": "අව්ව තියෙනවා", "mainly clear": "ගොඩක් දුරට පැහැදිලියි",
    "partly cloudy": "ටිකක් වලාකුළු", "cloudy": "වලාකුළු",
    "overcast": "වලාකුළු පිරිලා", "fog": "මීදුම", "mist": "මීදුම",
    "light rain": "පොඩි වැස්සක්", "rain": "වැස්ස",
    "heavy rain": "තද වැස්ස", "thunderstorm": "ගුගුරනවා, වැස්ස",
}


def _condition_text(lang, condition):
    key = str(condition or "").strip().lower()
    if lang == language.SINGLISH:
        return _CONDITION_SINGLISH.get(key, condition)
    if lang == language.SINHALA:
        return _CONDITION_SINHALA.get(key, condition)
    return condition


def _weather_reply(lang, city, tomorrow=False):
    """Live weather (Open-Meteo, wttr.in fallback), honest failure.

    On failure the per-source error detail is included so a live
    failure can be diagnosed from the reply itself instead of a
    bare "hoyaganna bari una".
    """
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    result, detail = weather.get_weather_detailed(
        city, tomorrow=tomorrow)
    if not result:
        reply = pick(
            "%s කාලගුණය හොයාගන්න බැරි වුණා. Internet එක බලලා "
            "ආයෙත් අහන්න." % city,
            "%s weather eka hoyaganna bari una. Internet eka "
            "balala ayeth ahanna." % city,
            "I couldn't get the weather for %s. Check the "
            "internet and ask again." % city)
        if detail:
            reply += pick(" (හේතුව: %s)" % detail,
                          " (Hethuwa: %s)" % detail,
                          " (Reason: %s)" % detail)
        return reply
    place = result.get("city") or city
    parts = []
    temp = _num(result.get("temperature_c"))
    if temp is not None:
        parts.append("%s°C" % temp)
    if result.get("condition"):
        parts.append(_condition_text(lang, result["condition"]))
    feels = _num(result.get("feels_like_c"))
    humidity = _num(result.get("humidity_percent"))
    wind = _num(result.get("wind_kmh"))
    high = _num(result.get("high_c"))
    low = _num(result.get("low_c"))
    rain = _num(result.get("rain_chance_percent"))
    detail = []
    if feels is not None:
        detail.append(pick("දැනෙන විදිහ %s°C වගේ" % feels,
                           "denena widiya %s°C wage" % feels,
                           "feels like %s°C" % feels))
    if humidity is not None:
        detail.append("humidity %s%%" % humidity)
    if wind is not None:
        detail.append(pick("සුළඟ %s km/h" % wind,
                           "wind eka %s km/h" % wind,
                           "wind %s km/h" % wind))
    today = []
    if high is not None and low is not None:
        if tomorrow:
            today.append(pick(
                "හෙට උපරිම %s°C, අවම %s°C" % (high, low),
                "heta high %s°C, low %s°C" % (high, low),
                "tomorrow's high %s°C, low %s°C" % (high, low)))
        else:
            today.append(pick(
                "අද උපරිම %s°C, අවම %s°C" % (high, low),
                "ada high %s°C, low %s°C" % (high, low),
                "today's high %s°C, low %s°C" % (high, low)))
    if rain is not None:
        today.append(pick("වැස්ස chance එක %s%%" % rain,
                          "wassa chance eka %s%%" % rain,
                          "rain chance %s%%" % rain))
    if tomorrow:
        # Real heta forecast (Open-Meteo daily index 1 /
        # wttr.in weather[1]) - never today dressed as heta.
        reply = pick("හෙට %s කාලගුණය: " % place,
                     "Heta %s wala weather eka: " % place,
                     "Weather in %s tomorrow: " % place)
        # Temperature part is the forecast high; the high/low
        # detail below says so, so drop the bare temp part.
        parts = [part for part in parts
                 if not part.endswith("°C")]
    else:
        reply = pick("අද %s කාලගුණය: " % place,
                     "Ada %s wala weather eka: " % place,
                     "Weather in %s today: " % place)
    reply += ", ".join(parts) + "."
    if detail:
        reply += " " + ", ".join(detail) + "."
    if today:
        reply += " " + ", ".join(today) + "."
    return reply + " (%s)" % result.get("source", "Open-Meteo")


_DAY_WORDS = {
    "today": ("ada", "today", "අද"),
    "tomorrow": ("heta", "tomorrow", "හෙට"),
}


def _day_items(day):
    """Saved items that belong to `day` ('today'/'tomorrow').

    An item counts only when it names that day and not the
    other one, so a "heta 6ta gym" fact can never be reported
    as today's work (live bug: "ada wada monawada" answered
    with tomorrow's plan).
    """
    mine = _DAY_WORDS[day]
    other = _DAY_WORDS["tomorrow" if day == "today" else "today"]
    items = []

    def belongs(text):
        low = str(text or "").lower()
        return any(w in low for w in mine) and not any(
            w in low for w in other)

    for item in memory.all_reminders():
        text = item.get("text", "") if isinstance(item, dict) \
            else str(item)
        if belongs(text):
            items.append(text)
    for key, value in memory.all_facts().items():
        if belongs(value):
            items.append("%s: %s" % (key, value))
    for note in memory.all_notes():
        if belongs(note):
            items.append(str(note))
    return items


def _day_work_reply(lang, lower):
    """'Ada wada monawada?' -> TODAY's saved work only.

    'Heta wada/plan eka' is the mirror image. Returns None
    when the phrase is not a day-work question (weather, date
    and feature requests are not).
    """
    # Question forms only: a statement like "satahana: ada
    # wada iwara una" (a note) or "mama ada monada kale"
    # (past) is NOT asking for today's work list.
    match = re.match(
        r"(?:mage\s+|mata\s+)?(ada|heta|today|tomorrow)\s+"
        r"(?:wada|plan|schedule|work)(?:\s+eka(?:k)?)?"
        r"(?:\s+(?:monawada|monada|mokakda|kiyanna|hadanna|"
        r"hadala denna))?\s*[?.!]*$",
        lower)
    if not match:
        match = re.match(
            r"(?:mata\s+)?(ada|heta|today|tomorrow)\s+"
            r"(?:monawada|monada)\s+"
            r"(?:karanna thiyenne|wada|plan)\s*[?.!]*$",
            lower)
    if not match:
        match = re.match(
            r"(?:what(?:'s| is)?\s+(?:my\s+)?"
            r"(?:work|plan|schedule)\s+"
            r"(?:for\s+)?(today|tomorrow))\s*[?.!]*$",
            lower)
    if not match and re.match(
            r"(අද|හෙට)\s+(වැඩ|කරන්න තියෙන්නේ)", lower):
        day = "today" if lower.startswith("අද") else "tomorrow"
        match = True
    if not match:
        return None
    if match is not True:
        day = "today" if match.group(1) in ("ada", "today") \
            else "tomorrow"
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    items = _day_items(day)
    other_day = "tomorrow" if day == "today" else "today"
    other_items = _day_items(other_day)
    if day == "today":
        head = pick("අද වැඩ:", "Ada wada:", "Today's work:")
        empty = pick("අද වැඩ කියලා මුකුත් save කරලා නැහැ.",
                     "Ada wada kiyala mukuth save karala na.",
                     "Nothing saved for today.")
        other_head = pick("හෙට දේවල් තියෙනවා, ඒවා අද නෙවෙයි:",
                          "Heta dewal thiyenawa, ewa ada "
                          "newei:",
                          "Tomorrow has items, but they are "
                          "not today:")
    else:
        head = pick("හෙට වැඩ:", "Heta wada:", "Tomorrow's work:")
        empty = pick("හෙට වැඩ කියලා මුකුත් save කරලා නැහැ.",
                     "Heta wada kiyala mukuth save karala na.",
                     "Nothing saved for tomorrow.")
        other_head = pick("අද දේවල් තියෙනවා, ඒවා හෙට නෙවෙයි:",
                          "Ada dewal thiyenawa, ewa heta "
                          "newei:",
                          "Today has items, but they are "
                          "not tomorrow:")
    lines = [head] + ["- " + item for item in items] \
        if items else [empty]
    if other_items:
        lines.append(other_head)
        lines += ["- " + item for item in other_items]
    return "\n".join(lines)


def _teach_reply(lang, question, answer):
    """Save a taught Q&A and confirm in the user's language."""
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    if len(question) > memory.MAX_QUESTION_LEN or \
            len(answer) > memory.MAX_ANSWER_LEN:
        return pick(
            "ඒක ටිකක් දිග වැඩියි. කෙටියෙන් කියන්න.",
            "Eka tikak diga wadiyi. Ketiyen kiyanna.",
            "That's a bit too long. Please keep it shorter.")
    status = memory.learn(question, answer)
    if status == "full":
        return pick(
            "මම උගන්නපු දේවල් ගොඩක් තියාගෙන ඉන්නවා. එකක් අමතක "
            "කරලා අලුත් එකක් උගන්නන්න.",
            "Mama ugannapu dewal godak thiyagena innawa. Ekak "
            "amathaka karala aluth ekak ugannanna.",
            "I've learned a lot already. Forget one taught answer "
            "before teaching a new one.")
    if status == "empty":
        return pick(
            "ප්‍රශ්නයයි පිළිතුරයි දෙකම ඕනේ: 'ඉගෙන ගන්න: "
            "ප්‍රශ්නය = පිළිතුර'.",
            "Prashnayai uththarei dekama one: 'igena ganna: "
            "prashnaya = uththare'.",
            "I need both: 'learn: question = answer'.")
    memory.set_last_learned(question)
    if status == "updated":
        return pick(
            "හරි, පිළිතුර update කළා. '%s' ඇහුවොත් මම කියන්නේ: %s"
            % (question, answer),
            "Hari, uththare update kala. '%s' ahuwoth mama "
            "kiyanne: %s" % (question, answer),
            "Updated. If you ask '%s' I'll say: %s" % (question, answer))
    return pick(
        "ඉගෙන ගත්තා! '%s' ඇහුවොත් මම කියන්නේ: %s" % (question, answer),
        "Igena gaththa! '%s' ahuwoth mama kiyanne: %s"
        % (question, answer),
        "Learned it! If you ask '%s' I'll say: %s" % (question, answer))


def _search_reply(lang, query):
    """Answer from the internet, with source. None if not found."""
    result = search.search(query, lang)
    if not result:
        return None
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    source = result.get("source") or "internet"
    link = result.get("link") or ""
    footer = pick("\n(මූලාශ්‍රය: %s%s)", "\n(Moolashraya: %s%s)",
                  "\n(Source: %s%s)") % (
                      source, (" - " + link) if link else "")
    return result["answer"] + footer



def _tor_error_reply(lang, exc):
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    return pick("Tor හරහා බලන්න බැරි වුණා: %s" % exc,
                "Tor haraha balanna bari una: %s" % exc,
                "I couldn't do that through Tor: %s" % exc)


def _tor_fetch_reply(lang, url):
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    try:
        page = tor_browser.fetch(url)
    except tor_browser.TorError as exc:
        return _tor_error_reply(lang, exc)
    title = page.get("title") or page["url"]
    text = (page.get("text") or "").strip()
    if not text:
        text = pick("(page එකේ කියවන්න text එකක් නැහැ)",
                    "(page eke kiyawanna text ekak na)",
                    "(no readable text on that page)")
    return "%s\n\n%s\n\n%s" % (
        title, text[:2500],
        pick("(Tor හරහා කියෙව්වේ: %s - මම කියෙව්වා විතරයි, "
             "login/form/download මුකුත් කළේ නැහැ)" % page["url"],
             "(Tor haraha kiyewwe: %s - mama kiyewwa witharai, "
             "login/form/download mukuth kale na)" % page["url"],
             "(Read through Tor: %s - read-only, no login, "
             "forms or downloads)" % page["url"]))


def _tor_search_reply(lang, query):
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    try:
        results = tor_browser.search(query)
    except tor_browser.TorError as exc:
        return _tor_error_reply(lang, exc)
    lines = [pick("Tor හරහා search කළා: %s" % query,
                  "Tor haraha search kala: %s" % query,
                  "Searched through Tor: %s" % query)]
    for i, item in enumerate(results, 1):
        lines.append("[%d] %s\n%s\n%s" % (
            i, item["title"], item["snippet"], item["link"]))
    lines.append(pick(
        "Link එකක් Tor හරහා කියවන්න 'tor: <link එක>' කියන්න.",
        "Link ekak Tor haraha kiyawanna 'tor: <link eka>' "
        "kiyanna.",
        "Say 'tor: <link>' to read one through Tor."))
    return "\n\n".join(lines)


def _tor_command_reply(lang, text, lower):
    """Tor door: status / fetch (.onion too) / search, or None.

    Runs before the API brain so 'tor: ...' never becomes a
    guessed answer, and a pasted .onion link is always read
    through Tor, never the normal internet.
    """
    clean = lower.strip(".!? ")
    if clean in {"tor", "tor status", "tor browser",
                 "tor browser status", "tor wada karanawada",
                 "tor eka thiyenawada", "tor access thiyenawada",
                 "tor browser ekata access thiyenawada"} or \
            re.search(r"\btor\b.*\b(status|wada karanawada|"
                      r"thiyenawada|access)\b", clean) and \
            not re.search(r"https?://|\.onion\b|search|hoyanna",
                          clean):
        return tor_browser.status_text(lang)
    match = re.match(
        r"(?:tor\s*(?:search|hoyanna)|tor\s+(?:eken|haraha)\s+"
        r"(?:search(?:\s+karanna)?|hoyanna)|tor\s+search\s+karanna)"
        r"\s*[:\-]?\s+(.+)$", text, re.IGNORECASE | re.DOTALL)
    if match:
        return _tor_search_reply(lang, match.group(1).strip())
    match = re.match(
        r"tor\s*[:\-]\s*(\S+.*)$", text,
        re.IGNORECASE | re.DOTALL)
    if match:
        target = match.group(1).strip()
        if re.search(r"\s", target) and "://" not in target \
                and ".onion" not in target.lower() \
                and "." not in target.split()[0]:
            return _tor_search_reply(lang, target)
        return _tor_fetch_reply(lang, target.split()[0])
    match = re.search(
        r"\btor\b[^\n]*?((?:https?://)?[\w.-]+\.[a-z]{2,}"
        r"(?:/\S*)?)", text, re.IGNORECASE)
    if match and re.search(
            r"\b(balanna|kiyawanna|open|read|fetch|yanna)\b",
            lower):
        return _tor_fetch_reply(lang, match.group(1))
    onion = re.search(
        r"((?:https?://)?[a-z2-7]{16,56}\.onion(?:/\S*)?)",
        text, re.IGNORECASE)
    if onion:
        return _tor_fetch_reply(lang, onion.group(1))
    return None


def _privacy_reply(lang):
    """One privacy text for exact + fuzzy paths (never diverge).

    Honest about the free API brain: when it is configured, the
    question + recent history go to the provider; memory/history
    themselves stay in JARVIS's permanent memory either way.
    """
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    base = pick(
        "මම telemetry යවන්නේ නැහැ, social media හොයන්නේ නැහැ. "
        "මුහුණේ/කටහඬේ templates ඔබේ phone browser එකේ විතරයි, "
        "cloud එකට යන්නේ නැහැ. Voice command audio එක ඔබේ "
        "server එකේ තේරුම් අරන් මකලා දානවා, save වෙන්නේ නැහැ. "
        "ඔබ කියන දේ සහ අපේ කතා history එක ඔබේම permanent "
        "memory එකේ තියෙනවා. Internet හොයද්දී ප්‍රශ්නයේ "
        "වචන විතරයි search එකට යන්නේ; Tor හරහා බලද්දී " 
        "page එක කියවනවා විතරයි (login/cookies නැහැ); "
        "JARVIS_SEARCH=off "
        "දාලා ඒක නවත්තන්න පුළුවන්.",
        "Mama telemetry yawanne na, social media hoyanne na. "
        "Muhune/katahade templates oyage phone browser ekema "
        "witharai, cloud ekata yanne na. Voice command audio "
        "eka oyage server eke therum aran makala danawa, save "
        "wenne na. Oya kiyana de saha ape katha history eka "
        "oyagema permanent memory eke thiyenawa. Internet "
        "hoyaddi prashnaye wachana witharai search ekata yanne; "
        "Tor haraha baladdi page eka kiyawanawa witharai "
        "(login/cookies na); "
        "JARVIS_SEARCH=off dala eka nawaththanna puluwan.",
        "No telemetry, no social-media searching. Face/voice "
        "templates stay only in your phone browser, never sent "
        "to the cloud. Voice command audio is transcribed on "
        "your own server and not stored. What you tell me and "
        "our conversation history live in your own permanent "
        "memory. Internet search sends only your question "
        "words; Tor browsing is read-only (no login/cookies); "
        "set JARVIS_SEARCH=off to disable search.")
    if model.api_configured():
        base += pick(
            " Free API brain එක on නිසා, ඔබේ ප්‍රශ්නයයි ලඟදි "
            "කතා කරපු history එකයි උත්තර දෙන්න API provider "
            "එකට යනවා. API එක අයින් කළත් memory එකයි history "
            "එකයි මා ගාවම තියෙනවා.",
            " Free API brain eka on nisa, oyage prashnayai langadi "
            "katha karapu history ekai uththara denna API provider "
            "ekata yanawa. API eka ain kalath memory ekai history "
            "ekai ma gawama thiyenawa.",
            " Because the free API brain is on, your question and "
            "recent conversation history go to the API provider "
            "to answer. Removing the API keeps your memory and "
            "history here with me.")
    return base


def _short(text, limit=120):
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _is_recall_request(lower):
    """'Kalin monada kare/katha kare?', 'mathakada kalin...' etc.

    Answered locally + instantly from permanent history - never
    sent to the API brain, which sounded like it had forgotten
    (Dulanjan, 2026-12-26: "eyata thama ekaparatama mathaka nane
    kalin monada kare kiyala").
    """
    if "patanganna" in lower or "patan ganna" in lower:
        return False  # resume, handled separately
    # Everyday phrases that merely CONTAIN kalin/mathakada are
    # not recall requests: a task to do now ("kalin api katha
    # karapu wage caption ekak hadanna"), his own forgetting
    # ("kalin monada une kiyala mata mathaka na"), or wanting
    # to thank someone ("kalin mata udaw karapu kenata sthuthi
    # kiyanna one") must not dump history at him.
    if re.search(r"\b(caption|poem|sinduwak|sindu|kathawak|"
                 r"hadanna|hadala denna|liyanna|liyala denna)\b",
                 lower) and not re.match(
                     r"kalin\s+(monada|monawada)\s+(kare|katha)", lower):
        return False
    if "mata mathaka na" in lower or "mata mathaka naha" in lower:
        return False
    # "Ithin kalin hadapu ekenwath thama wadak une nane?"
    # (screenshot 2027-01-02) is a complaint that the thing
    # built before does not work - NOT a recall request. The
    # kalin.*une pattern below dumped history/proposals/facts
    # at him instead of answering. Gmail-context handler (or
    # the brain, with history) answers it; never recall.
    if "hadapu eken" in lower or re.search(
            r"\bwadak?\b.*\b(une|wenne|karanne|karane)\s+"
            r"(na|nane|nadda|naththe)\b", lower):
        return False
    if re.search(r"\bsthuthi\s+kiyanna\s+one\b", lower):
        return False
    # "gym yanna kalin monada kanna one" - here kalin means
    # "before" (pre-workout food), not "what did we do before".
    # The broad kalin.*monada pattern below hijacked it into a
    # history dump (interface test, 2026-12-27).
    if re.search(r"\b(gym|workout|exercise)\b.*\bkalin\b.*"
                 r"\b(kanna|kana|kaama|kama|food|eat)\b", lower) \
            or re.search(r"(gym|ව්‍යායාම).*කලින්.*(කන්න|කෑම)",
                         lower):
        return False
    patterns = (
        r"kalin\b.*\b(monada|monawada|mokakda|mokadda|kare|"
        r"karapu|katha|kiwwe|une)\b",
        r"\b(monada|monawada)\b.*\bkalin\b.*\b(kare|katha|une)\b",
        r"mathakada\b.*\b(kalin|api|oya|mama)\b",
        r"kalin\b.*mathakada",
        r"anthimata\b.*\b(monada|mokakda|kare|katha)\b",
        r"api\b.*\b(katha kale|katha karapu|kare)\b.*"
        r"\b(mokakda|monada|monawada)\b",
        r"what did we (do|talk|discuss)",
        r"do you remember what",
        r"what (have|did) (we|you) (done|do) (before|earlier|last)",
        r"කලින්.*(මොනවද|මොකක්ද|කළේ|කතා|කිව්වේ)",
        r"මතකද.*කලින්",
        r"අන්තිමට.*(මොනවද|කළේ|කතා)",
    )
    return any(re.search(p, lower) for p in patterns)


def _history_recall_reply(lang):
    """Instant recall from permanent history+proposals+facts.

    No API call: this must work immediately, offline, and after
    any brain swap. Summarizes the last real topics/actions with
    dates, recent proposals and remembered facts.
    """
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    data = memory._load()  # one load for history+facts
    turns = [t for t in data.get("history", [])
             if isinstance(t, dict)]
    # Last substantive topics, newest last, skipping trivial,
    # recall/resume and proposal approve/list turns.
    topics, seen = [], set()
    for turn in reversed(turns):
        user = str(turn.get("user", "")).strip()
        lower = user.lower().strip(".!?…").strip()
        if not lower or lower in _TRIVIAL_TURNS:
            continue
        if _is_recall_request(lower) or _is_resume_request(lower):
            continue
        if re.match(r"proposal\s+#?\d+", lower):
            continue
        if lower in seen:
            continue
        seen.add(lower)
        topics.append(turn)
        if len(topics) >= 3:
            break
    topics.reverse()
    items = proposals.all_proposals()[-1:]
    facts = data.get("facts", {})
    if not topics and not items and not facts:
        return pick(
            "අපි කලින් කරපු/කතා කරපු දෙයක් මගේ history එකේ "
            "නැහැ තාම.",
            "Api kalin karapu/katha karapu deyak mage history "
            "eke na thama.",
            "There's nothing we did or talked about in my "
            "history yet.")
    lines = [pick("ඔව්, මතකයි. අපි කලින් කතා කළේ/කළේ මේවා:",
                  "Ow, mathakai. Api kalin katha kale/kare mewa:",
                  "Yes, I remember. We talked about / did these:")]
    for turn in topics:
        when = str(turn.get("at", ""))[:16].replace("T", " ")
        lines.append("- %s %s" % (when, _short(turn.get("user", ""), 70)))
    if items:
        lines.append(pick("Code proposals:",
                          "Code proposals:", "Code proposals:"))
        for item in items:
            when = str(item.get("created", ""))[:16].replace("T", " ")
            lines.append("- #%d [%s] %s (%s)"
                         % (item.get("id"), item.get("status"),
                            _short(item.get("title", ""), 80), when))
    if facts:
        lines.append(pick(
            "මතක තියාගත් දේවල්: %s" % ", ".join(
                "%s=%s" % kv for kv in list(facts.items())[:3]),
            "Mathaka thiyagath dewal: %s" % ", ".join(
                "%s=%s" % kv for kv in list(facts.items())[:3]),
            "Remembered: %s" % ", ".join(
                "%s=%s" % kv for kv in list(facts.items())[:3])))
    return "\n".join(lines)


def _parse_stamp(value):
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except Exception:
        return None


def _elapsed_text(start, lang):
    """'winadi 12k' since a stamp, or '' if unknown."""
    begin = _parse_stamp(start)
    if begin is None:
        return ""
    now = clock.now()
    if begin.tzinfo is None:
        begin = begin.replace(tzinfo=now.tzinfo)
    seconds = max(0, int((now - begin).total_seconds()))
    if seconds < 90:
        return language.pick(lang, "තත්පර %dක්" % seconds,
                             "second %dk" % seconds,
                             "%d seconds" % seconds)
    minutes = seconds // 60
    if minutes < 90:
        return language.pick(lang, "විනාඩි %dක්" % minutes,
                             "winadi %dk" % minutes,
                             "%d minutes" % minutes)
    hours, minutes = divmod(minutes, 60)
    return language.pick(lang, "පැය %dයි විනාඩි %dක්" % (hours, minutes),
                         "paya %dai winadi %dk" % (hours, minutes),
                         "%dh %dm" % (hours, minutes))


def _is_proposal_followup(lower):
    """Follow-ups about the latest proposal/feature work.

    Exact screenshot phrases (2026-12-26): "Eka iwara unama oba
    mata eya penwanawada?", "Ko thama nadda?", "Ai dan mama allow
    kare?", "Hari karanna dan kochchara welawada mama oyata eka
    kiyala?" - Gemini hallucinated a pending card, re-approved an
    applied proposal, and answered clock time. These are answered
    locally from real proposal status + history, never the API.
    """
    cmd = lower.strip().strip(".!?…").strip()
    cmd = cmd.replace("balannako", "balanna")
    if cmd in {"ko thama nadda", "ko thama nedda", "thama nadda",
               "eka iwara unama oba mata eya penwanawada",
               "eka iwara unama mata penwanawada",
               "ai dan mama allow kare", "ai mama allow kare",
               "mama allow karane", "dan mama allow karane"}:
        return True
    # Elapsed-time question: "kochchara welawada ... kiyala" asks
    # how long since he said it - NOT the clock time.
    if "kochchara welawada" in cmd and any(
            w in cmd for w in ("kiyala", "kare", "karanna", "kiwwe")):
        return True
    if ("iwara unama" in cmd and "penwan" in cmd) or \
            ("allow kare" in cmd and "ai" in cmd):
        return True
    # Screenshot 2026-12-27: "Proposal #3 mokada une?", "Eka
    # danatamath karala thiyenne. Eth ai wada karanne naththe?",
    # "Ko ithin mata kisima features ekak add una kiyala update
    # ekak dunne nane?" - brain invented pending / vague excuses.
    if re.search(r"proposal\s*#?\d+.*(mokada une|mokakda une|status)", cmd):
        return True
    if "danatamath karala" in cmd or "wada karanne naththe" in cmd:
        return True
    if "feature" in cmd and "update" in cmd and ("dunne na" in cmd or "nane" in cmd):
        return True
    return False


def _is_sim_code_followup(lower):
    """IMG_2283: "Ithin eka nisa thama mama oyata kiuwe ehema
    karanna puluwan code ekak hadanna kiyala. Ai oya ehema
    karanne naththe?" - right after the honest SIM answer. It
    fell through to the API brain, which errored, so he got the
    API-error/teach fallback instead of the real explanation:
    code cannot grant operator access. Answered locally."""
    cmd = lower.strip().strip(".!?…").strip()
    asks_why_not = bool(re.search(
        r"\bai\b.*(karanna|karanne|hadanna).*(naththe|natthe|"
        r"naththa|ba)\b", cmd))
    if not asks_why_not:
        return False
    # The exact screenshot wording names no topic (the SIM topic
    # is in the previous turn), so it matches on its own.
    if "ehema karanna puluwan code" in cmd and \
            ("kiuwe" in cmd or "kiwwe" in cmd or "kiuwa" in cmd):
        return True
    # Broader variants need SIM/phone context in the message, the
    # recent history, or the latest proposal, so a generic
    # "code ekak hadanna, ai karanne naththe?" about something
    # else is not hijacked into a SIM answer.
    if "code" not in cmd:
        return False
    context = cmd
    for turn in memory.all_history()[-4:]:
        context += " " + str(turn.get("user", "")).lower()
        context += " " + str(turn.get("jarvis", "")).lower()
    items = proposals.all_proposals()
    if items:
        context += " " + str(items[-1].get("title", "")).lower()
    return any(w in context for w in (
        "sim", "operator", "find my", "phone eka hoyanna",
        "phone hoyanna", "location"))


def _proposal_status_reply(lang):
    """Real status of the latest proposal; no hallucinated cards."""
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    items = proposals.all_proposals()
    if not items:
        return pick(
            "තාම proposal එකක් නැහැ. අලුත් feature එකක් ඕනේ නම් "
            "කියන්න, මම proposal එකක් හදලා approval card එක "
            "පෙන්නන්නම්.",
            "Thama proposal ekak na. Aluth feature ekak one nam "
            "kiyanna, mama proposal ekak hadala approval card eka "
            "penwannam.",
            "No proposal yet. Ask for a new feature and I'll "
            "create one and show the approval card.")
    item = items[-1]
    status = item.get("status", "")
    title = _short(item.get("title", ""), 80)
    # When did he ask? Proposal created stamp, else matching turn.
    asked = item.get("created", "")
    request = str(item.get("request", "")).lower()
    for turn in reversed(memory.all_history()):
        user = str(turn.get("user", "")).lower()
        if request and request[:30] in user:
            asked = turn.get("at", asked)
            break
    elapsed = _elapsed_text(asked, lang)
    asked_text = ""
    if elapsed:
        asked_text = pick(
            " ඔබ ඒක කියලා දැන් %s ගිහින්." % elapsed,
            " Oya eka kiyala dan %s gihin." % elapsed,
            " You asked %s ago." % elapsed)
    if status == "applied":
        commit = str(item.get("commit_sha", ""))[:7]
        if "sim" in title.lower():
            return pick(
                "Proposal #%d (%s) apply වෙලා ඉවරයි ✅ commit %s. දැන් card එකක් නැහැ. Test කරන්න 'sim eka haraha phone eka hoyanna' කියන්න - ඇත්ත උත්තරේ SIM location මට ගන්න බැහැ කියන එකයි, බොරු tower එකක් නැහැ.%s" % (item.get("id"), title, commit, asked_text),
                "Proposal #%d (%s) apply wela iwarai ✅ commit %s. Dan card ekak na, ayeth approve karanna one na. Test karanna 'sim eka haraha phone eka hoyanna' kiyanna - aththa uththare SIM location mata ganna ba kiyana ekai, boru tower ekak na.%s" % (item.get("id"), title, commit, asked_text),
                "Proposal #%d (%s) is applied ✅ commit %s. No card now. Test with 'sim eka haraha phone eka hoyanna' - the honest answer is I cannot get SIM location, no fake tower.%s" % (item.get("id"), title, commit, asked_text))
        return pick(
            "Proposal #%d (%s) apply වෙලා ඉවරයි ✅ GitHub commit "
            "%s. දැන් approval card එකක් නැහැ, ආයෙත් approve "
            "කරන්න ඕනේ නැහැ. Render එක auto deploy වෙනවා; "
            "deploy ඉවර වුණාම අලුත් feature එක test කරන්න "
            "පුළුවන්.%s" % (item.get("id"), title, commit, asked_text),
            "Proposal #%d (%s) apply wela iwarai ✅ GitHub commit "
            "%s. Dan approval card ekak na, ayeth approve karanna "
            "one na. Render eka auto deploy wenawa; deploy iwara "
            "unama aluth feature eka test karanna puluwan.%s"
            % (item.get("id"), title, commit, asked_text),
            "Proposal #%d (%s) is already applied ✅ GitHub commit "
            "%s. There is no approval card now and nothing to "
            "approve again. Render auto-deploys; test the new "
            "feature once the deploy finishes.%s"
            % (item.get("id"), title, commit, asked_text))
    if status == "pending":
        return pick(
            "Proposal #%d (%s) තාම ඔබේ approval එක බලන් ඉන්නවා. "
            "කොළ පාට card එක type කරන තැනට උඩින් තියෙනවා, "
            "නැත්නම් 'proposal %d allow karanna' කියන්න.%s"
            % (item.get("id"), title, item.get("id"), asked_text),
            "Proposal #%d (%s) thama oyage approval eka balan "
            "innawa. Kola paata card eka type karana thanata udin "
            "thiyenawa, nathnam 'proposal %d allow karanna' "
            "kiyanna.%s"
            % (item.get("id"), title, item.get("id"), asked_text),
            "Proposal #%d (%s) is still waiting for your approval. "
            "The green card is above the message box, or say "
            "'proposal %d allow karanna'.%s"
            % (item.get("id"), title, item.get("id"), asked_text))
    return pick(
        "Proposal #%d (%s) status එක: %s. දැන් approval card "
        "එකක් නැහැ.%s" % (item.get("id"), title, status, asked_text),
        "Proposal #%d (%s) status eka: %s. Dan approval card "
        "ekak na.%s" % (item.get("id"), title, status, asked_text),
        "Proposal #%d (%s) status: %s. No approval card now.%s"
        % (item.get("id"), title, status, asked_text))


def _is_version_request(lower):
    """'Oyage version eka mokakda?' - answered locally, never
    invented by the brain (it claimed v1.0, IMG_2278)."""
    cmd = lower.strip().strip(".!?…").strip()
    if cmd in {"version", "version eka", "oyage version eka",
               "jarvis version", "jarvis version eka"}:
        return True
    return bool(re.search(
        r"\bversion\b.*\b(mokakda|mokadda|kiyada|what)\b|"
        r"\b(oyage|jarvis|your)\b.*\bversion\b|"
        r"what version|version එක", cmd))


def _version_reply(lang):
    stages = "; ".join(version.STAGES)
    return language.pick(
        lang,
        "මගේ version එක JARVIS v%s. අන්තිම update එක: %s. "
        "තියෙන දේවල්: %s." % (version.VERSION, version.UPDATED,
                               stages),
        "Mage version eka JARVIS v%s. Anthima update eka: %s. "
        "Thiyena dewal: %s." % (version.VERSION, version.UPDATED,
                                stages),
        "My version is JARVIS v%s. Last update: %s. Includes: %s."
        % (version.VERSION, version.UPDATED, stages))


def _is_update_time_request(lower):
    """'Aluth update eka una welawa kiyada?' asks WHEN the last
    update happened - NOT the clock time (IMG_2278 bug)."""
    cmd = lower.strip().strip(".!?…").strip()
    if "update" not in cmd and "අප්ඩේට්" not in cmd:
        return False
    return bool(re.search(
        r"(aluth|anthima|last|latest)?.*update.*"
        r"(una|une|welawa|kiyada|kawadda|dinaya|when|time)|"
        r"update එක.*(වුණ|වෙලාව|කීයද|කවද්ද)", cmd))


def _update_time_reply(lang):
    """Last update from version info + latest proposal/action/
    history activity. Never the current clock time."""
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    lines = [pick(
        "අන්තිම update එක වුණේ %s (JARVIS v%s)."
        % (version.UPDATED, version.VERSION),
        "Anthima update eka une %s (JARVIS v%s)."
        % (version.UPDATED, version.VERSION),
        "The last update was %s (JARVIS v%s)."
        % (version.UPDATED, version.VERSION))]
    # Latest real activity, for context - labelled as activity,
    # not claimed as an update.
    activity = []
    for item in proposals.all_proposals():
        stamp = item.get("decided") or item.get("created") or ""
        if stamp:
            activity.append((str(stamp), "proposal #%s (%s)"
                             % (item.get("id"), item.get("status"))))
    for item in actions.all_actions():
        stamp = item.get("decided") or item.get("created") or ""
        if stamp:
            activity.append((str(stamp), "action #%s (%s)"
                             % (item.get("id"), item.get("status"))))
    for turn in memory.all_history():
        user = str(turn.get("user", "")).lower()
        if _is_version_request(user) or \
                _is_update_time_request(user):
            continue
        if turn.get("at"):
            activity.append((str(turn["at"]), pick(
                "අන්තිම කතාව", "anthima kathawa",
                "last conversation")))
    if activity:
        stamp, what = max(activity)
        when = stamp[:16].replace("T", " ")
        lines.append(pick(
            "අන්තිමට වුණු දේ: %s - %s." % (when, what),
            "Anthimata unu de: %s - %s." % (when, what),
            "Latest activity: %s - %s." % (when, what)))
    return "\n".join(lines)


def _is_deploy_status_request(lower):
    """IMG_2284: "Deploy unama hari kiyala mama danaganne
    kohomada?" - how does he know a deploy succeeded? The brain
    invented a nonsense test phrase ('mage ekak test karanna'),
    which then hit the API-error fallback. Answered locally
    from the running version stamp, never the API."""
    cmd = lower.strip().strip(".!?…").strip()
    if "deploy" in cmd or "ඩිප්ලෝයි" in cmd:
        return bool(re.search(
            r"danaganne|danne kohomada|kohomada.*(danaganne|"
            r"balanna|check)|hari ?da|una ?da|unama|iwara ?da|"
            r"live ?da|hari kiyala|how.*know|is.*(done|live|"
            r"finished)|වෙලාද|වුණාම|දැනගන්නේ|හරිද", cmd))
    return bool(re.search(
        r"(aluth|anthima) (version|update) eka live ?da|"
        r"how do i know.*(update|version).*(live|done)", cmd))


def _deploy_status_reply(lang):
    """Proof from the code answering right now: if this reply
    arrives, this version is the one running/live. He does not
    need to open the Render dashboard himself."""
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    return pick(
        "Deploy එක හරි කියලා දැනගන්න ලේසිම විදිහ මේකයි: මම "
        "දැන් මේ උත්තරේ දෙනවා කියන්නේ දැන් දුවන code එක live. "
        "මගේ version එක JARVIS v%s, අන්තිම update එක %s. අලුත් "
        "deploy එකක් බලන්න 'oyage version eka mokakda' කියලා "
        "අහන්න; update වෙලාව අලුත් වෙලා නම් අලුත් එක live. "
        "නැත්නම් 'mage ekak test karanna' කියන්න, මම මෙතනම "
        "test කරලා පෙන්නන්නම්. Render dashboard එක බලන්න "
        "ඔබට ඕනේ නැහැ."
        % (version.VERSION, version.UPDATED),
        "Deploy eka hari kiyala danaganna lesima widiya mekai "
        "Dulanjan: mama dan me uththare denawa kiyanne dan duwana "
        "code eka live. Mage version eka JARVIS v%s, anthima "
        "update eka %s. Aluth deploy ekak balanna 'oyage version "
        "eka mokakda' kiyala ahanna; update welawa aluth wela nam "
        "aluth eka live. Nathnam 'mage ekak test karanna' "
        "kiyanna, mama methanama test karala pennannam. Render "
        "dashboard eka balanna oyata one na."
        % (version.VERSION, version.UPDATED),
        "The easiest way to know a deploy worked: if I am "
        "answering now, the code running now is live. My version "
        "is JARVIS v%s, last update %s. To check a new deploy, "
        "ask 'oyage version eka mokakda'; if the update time is "
        "newer, the new one is live. Or say 'mage ekak test "
        "karanna' and I will run a test here. You do not need to "
        "open the Render dashboard."
        % (version.VERSION, version.UPDATED))


def _is_self_test_request(lower):
    """IMG_2284: "Mage ekak test karanna." - the test phrase the
    brain itself told him to type. It matched nothing, fell to
    the API, errored, and he got the teach fallback. Run a real
    local self-test instead. Exact/short forms only, so e.g.
    'photo ekak test karanna' is not hijacked."""
    cmd = lower.strip().strip(".!?…").strip()
    cmd = cmd.replace("balannako", "balanna")
    if cmd in {"mage ekak test karanna", "mage eka test karanna",
               "ekak test karanna", "eka test karanna",
               "test karanna", "test ekak karanna",
               "oyawa test karanna", "jarvis test karanna",
               "mage ekak test karannako", "self test",
               "test එකක් කරන්න", "එකක් test කරන්න",
               "මගේ එකක් test කරන්න"}:
        return True
    return bool(re.fullmatch(
        r"(mage )?(ekak|eka) test karanna(ko)?", cmd))


def _self_test_reply(lang):
    """Real local checks, reported plainly: version/update,
    Dubai time, memory and saved-item counts, latest proposal.
    No API call, so no API-error fallback."""
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    items = proposals.all_proposals()
    if items:
        latest = items[-1]
        proposal_line = pick(
            "අන්තිම proposal එක: #%d [%s] %s"
            % (latest.get("id"), latest.get("status"),
               _short(latest.get("title", ""), 60)),
            "Anthima proposal eka: #%d [%s] %s"
            % (latest.get("id"), latest.get("status"),
               _short(latest.get("title", ""), 60)),
            "Latest proposal: #%d [%s] %s"
            % (latest.get("id"), latest.get("status"),
               _short(latest.get("title", ""), 60)))
    else:
        proposal_line = pick("Proposals: තාම නැහැ",
                             "Proposals: thama na",
                             "Proposals: none yet")
    return "\n".join([
        pick("හරි Dulanjan, මම test කළා ✅ මම online, මේ "
             "උත්තරේ දෙන code එක live.",
             "Hari Dulanjan, mama test kala ✅ Mama online, me "
             "uththare dena code eka live.",
             "Okay Dulanjan, I ran the test ✅ I am online and "
             "the code answering you is live."),
        pick("Version එක: JARVIS v%s (අන්තිම update එක %s)"
             % (version.VERSION, version.UPDATED),
             "Version eka: JARVIS v%s (anthima update eka %s)"
             % (version.VERSION, version.UPDATED),
             "Version: JARVIS v%s (last update %s)"
             % (version.VERSION, version.UPDATED)),
        _time_reply(lang),
        pick("මතකය: facts %d, උගන්නපු දේවල් %d, සටහන් %d, "
             "reminders %d"
             % (len(memory.all_facts()), len(memory.all_learned()),
                len(memory.all_notes()),
                len(memory.all_reminders())),
             "Mathakaya: facts %d, ugannapu dewal %d, satahan "
             "%d, reminders %d"
             % (len(memory.all_facts()), len(memory.all_learned()),
                len(memory.all_notes()),
                len(memory.all_reminders())),
             "Memory: %d facts, %d taught answers, %d notes, "
             "%d reminders"
             % (len(memory.all_facts()), len(memory.all_learned()),
                len(memory.all_notes()),
                len(memory.all_reminders()))),
        pick("Documents %d, actions %d"
             % (len(documents.all_documents()),
                len(actions.all_actions())),
             "Documents %d, actions %d"
             % (len(documents.all_documents()),
                len(actions.all_actions())),
             "Documents %d, actions %d"
             % (len(documents.all_documents()),
                len(actions.all_actions()))),
        proposal_line,
    ])


def _memory_overview_reply(lang):
    """Facts vs taught answers are different stores; listing only
    one made Dulanjan think the other was forgotten. Always show
    both, clearly labelled (learned-vs-facts fix)."""
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    facts = memory.all_facts()
    learned = memory.all_learned()
    lines = [pick("මතක තියාගත් දේවල් (facts):",
                  "Mathaka thiyagath dewal (facts):",
                  "Remembered facts:")]
    if facts:
        lines += ["- %s: %s" % item for item in facts.items()]
    else:
        lines.append(pick("- තාම මුකුත් නැහැ", "- thama mukuth na",
                          "- none yet"))
    lines.append(pick("ඔබ උගන්නපු උත්තර (igena gath dewal):",
                      "Oya mata ugannapu dewal (igena gath dewal):",
                      "Answers you taught me (learned):"))
    if learned:
        lines += ["%d. %s = %s" % (i, item.get("q", ""),
                                   item.get("a", ""))
                  for i, item in enumerate(learned, 1)]
    else:
        lines.append(pick(
            "- තාම මුකුත් නැහැ. 'ඉගෙන ගන්න: ප්‍රශ්නය = පිළිතුර' "
            "කියලා උගන්නන්න.",
            "- thama mukuth na. 'igena ganna: prashnaya = "
            "uththare' kiyala ugannanna.",
            "- none yet. Try 'learn: question = answer'."))
    return "\n".join(lines)


def _history_view_reply(lang):
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    turns = memory.all_history(limit=10)
    if not turns:
        return pick("History එකේ මුකුත් නැහැ තාම.",
                    "History eke mukuth na thama.",
                    "No conversation history yet.")
    header = pick("අන්තිම කතා ටික:\n", "Anthima katha tika:\n",
                  "Our recent conversation:\n")
    lines = []
    for turn in turns:
        when = str(turn.get("at", ""))[:16].replace("T", " ")
        lines.append("[%s] Oya: %s" % (when, _short(turn.get("user", ""))))
        lines.append("JARVIS: %s" % _short(turn.get("jarvis", "")))
    return header + "\n".join(lines)


_QUESTION_WORDS = (
    "mokakda", "mokadda", "kawda", "kawuda", "koheda", "kohe ",
    "kawadda", "kiyada", "kohomada", "ai ", "what", "who", "where",
    "when",
    "why", "how", "which",
    "මොකක්ද", "කවුද", "කොහෙද", "කවදාද", "කීයද", "කොහොමද", "ඇයි",
)



def _no_pending_proposals_reply(lang):
    """No pending proposal: say so plainly, name the latest
    decided one, and do NOT offer to approve anything again
    (live bug 2027-01-02: "ow allow karanna" after #7/#8 were
    applied got the generic "therenne na" reply)."""
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    items = proposals.all_proposals()
    if not items:
        return pick(
            "Pending proposals මුකුත් නැහැ. තාම proposal එකක්ම "
            "නැහැ, allow කරන්න දෙයක් නැහැ.",
            "Pending proposals mukuth na. Thama proposal ekakma "
            "na, allow karanna deyak na.",
            "No pending proposals. There is no proposal yet, so "
            "there is nothing to allow.")
    item = items[-1]
    title = _short(item.get("title", ""), 80)
    status = item.get("status", "")
    if status == "applied":
        commit = str(item.get("commit_sha", ""))[:7]
        return pick(
            "Pending proposals මුකුත් නැහැ ✅ අන්තිම එක Proposal "
            "#%d (%s) allow වෙලා, apply වෙලත් ඉවරයි, commit %s. "
            "දැන් card එකක් නැහැ, ආයෙත් allow කරන්න දෙයක් නැහැ."
            % (item.get("id"), title, commit),
            "Pending proposals mukuth na ✅ Anthima eka Proposal "
            "#%d (%s) allow wela, apply wela iwarai, commit %s. "
            "Dan card ekak na, ayeth allow karanna deyak na."
            % (item.get("id"), title, commit),
            "No pending proposals ✅ The latest, Proposal #%d "
            "(%s), was allowed and is already applied, commit %s. "
            "There is no card now and nothing to allow again."
            % (item.get("id"), title, commit))
    if status == "approved_awaiting_token":
        return pick(
            "Pending proposals මුකුත් නැහැ. Proposal #%d (%s) "
            "allow වෙලා ඉවරයි, apply වෙන්න GitHub token එක "
            "බලන් ඉන්නවා. ආයෙත් allow කරන්න ඕනේ නැහැ."
            % (item.get("id"), title),
            "Pending proposals mukuth na. Proposal #%d (%s) "
            "allow wela iwarai, apply wenna GitHub token eka "
            "balan innawa. Ayeth allow karanna one na."
            % (item.get("id"), title),
            "No pending proposals. Proposal #%d (%s) is already "
            "allowed and waiting for the GitHub token to apply. "
            "Nothing to allow again." % (item.get("id"), title))
    return pick(
        "Pending proposals මුකුත් නැහැ. අන්තිම එක Proposal #%d "
        "(%s) status එක: %s. Allow කරන්න pending එකක් නැහැ."
        % (item.get("id"), title, status),
        "Pending proposals mukuth na. Anthima eka Proposal #%d "
        "(%s) status eka: %s. Allow karanna pending ekak na."
        % (item.get("id"), title, status),
        "No pending proposals. The latest, Proposal #%d (%s), "
        "has status: %s. Nothing pending to allow."
        % (item.get("id"), title, status))


def _pending_proposals_reply(lang):
    """Pending-only list (live bug 2027-01-02: asking for the
    pending list showed rejected/applied proposals too)."""
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    pending = proposals.pending_proposals()
    if not pending:
        return _no_pending_proposals_reply(lang)
    lines = ["#%d [pending] %s" % (p.get("id"), p.get("title", ""))
             for p in pending]
    footer = pick(
        "\nAllow කරන්න 'proposal <අංකය> allow karanna', එපා නම් "
        "'proposal <අංකය> epa' කියන්න.",
        "\nAllow karanna 'proposal <ankaya> allow karanna', epa "
        "nam 'proposal <ankaya> epa' kiyanna.",
        "\nSay 'proposal <number> allow karanna' to allow, or "
        "'proposal <number> epa' to reject.")
    return "Pending proposals:\n" + "\n".join(lines) + footer


def _allow_why_reply(lang, ids):
    """'Ai allow une naththe?' answered from real status.

    Live bug 2027-01-02: after #7/#8 were applied this only
    dumped the full list, so it looked like the allow had not
    worked. Explain that it DID allow/apply when it did."""
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    if ids:
        items = [proposals.get_proposal(pid) for pid in ids]
    else:
        all_items = proposals.all_proposals()
        items = all_items[-1:]
    if not items:
        return pick(
            "Allow වුණේ නැත්තේ තාම proposal එකක්ම නැති නිසා. "
            "Pending proposal එකක් නැහැ.",
            "Allow une naththe thama proposal ekakma nathi nisa. "
            "Pending proposal ekak na.",
            "Nothing was allowed because there is no proposal "
            "yet. No pending proposal.")
    replies = []
    for item, pid in zip(items, ids or [items[0].get("id")]):
        if item is None:
            replies.append(pick(
                "Proposal #%d කියලා එකක් නැහැ, ඒ නිසා allow "
                "වෙන්න දෙයක් තිබුණේ නැහැ." % pid,
                "Proposal #%d kiyala ekak na, e nisa allow wenna "
                "deyak thibune na." % pid,
                "There is no Proposal #%d, so there was nothing "
                "to allow." % pid))
            continue
        title = _short(item.get("title", ""), 80)
        status = item.get("status", "")
        if status == "applied":
            commit = str(item.get("commit_sha", ""))[:7]
            replies.append(pick(
                "Allow වුණේ නැහැ නෙවෙයි Dulanjan — Proposal #%d "
                "(%s) allow වෙලා, apply වෙලත් ඉවරයි ✅ commit %s. "
                "ඒ නිසා pending list එකේ නැහැ, දැන් card එකක් "
                "නැහැ, ආයෙත් allow කරන්න ඕනේ නැහැ."
                % (item.get("id"), title, commit),
                "Allow une na newei Dulanjan — Proposal #%d (%s) "
                "allow wela, apply wela iwarai ✅ commit %s. "
                "E nisa pending list eke na, dan card ekak na, "
                "ayeth allow karanna one na."
                % (item.get("id"), title, commit),
                "It did allow, Dulanjan — Proposal #%d (%s) was "
                "allowed and is already applied ✅ commit %s. "
                "That is why it is not in the pending list; there "
                "is no card now and nothing to allow again."
                % (item.get("id"), title, commit)))
        elif status == "approved_awaiting_token":
            replies.append(pick(
                "Proposal #%d (%s) allow වෙලා ඉවරයි, apply වෙන්න "
                "GitHub token එක බලන් ඉන්නවා. Pending approval "
                "එකක් නෙවෙයි, ආයෙත් allow කරන්න ඕනේ නැහැ."
                % (item.get("id"), title),
                "Proposal #%d (%s) allow wela iwarai, apply wenna "
                "GitHub token eka balan innawa. Pending approval "
                "ekak newei, ayeth allow karanna one na."
                % (item.get("id"), title),
                "Proposal #%d (%s) is already allowed and waiting "
                "for the GitHub token to apply. It is not a "
                "pending approval; nothing to allow again."
                % (item.get("id"), title)))
        elif status == "pending":
            replies.append(pick(
                "Proposal #%d (%s) තාම pending, allow එක තාම "
                "ලැබිලා නැහැ. Allow කරන්න නම් 'proposal %d "
                "allow karanna' කියන්න."
                % (item.get("id"), title, item.get("id")),
                "Proposal #%d (%s) thama pending, allow eka thama "
                "labila na. Allow karanna nam 'proposal %d allow "
                "karanna' kiyanna."
                % (item.get("id"), title, item.get("id")),
                "Proposal #%d (%s) is still pending; the allow "
                "has not been received yet. Say 'proposal %d "
                "allow karanna' to allow it."
                % (item.get("id"), title, item.get("id"))))
        elif status == "apply_failed":
            replies.append(pick(
                "Proposal #%d (%s) allow වුණා, ඒත් apply එක fail "
                "වුණා. Status එක: apply_failed."
                % (item.get("id"), title),
                "Proposal #%d (%s) allow una, eth apply eka fail "
                "una. Status eka: apply_failed."
                % (item.get("id"), title),
                "Proposal #%d (%s) was allowed, but applying it "
                "failed. Status: apply_failed."
                % (item.get("id"), title)))
        else:
            replies.append(pick(
                "Proposal #%d (%s) status එක: %s. ඒ නිසා දැන් "
                "allow කරන්න pending එකක් නැහැ."
                % (item.get("id"), title, status),
                "Proposal #%d (%s) status eka: %s. E nisa dan "
                "allow karanna pending ekak na."
                % (item.get("id"), title, status),
                "Proposal #%d (%s) status: %s. So there is no "
                "pending proposal to allow now."
                % (item.get("id"), title, status)))
    return "\n".join(replies)


def _latest_gmail_proposal():
    for item in reversed(proposals.all_proposals()):
        blob = (str(item.get("title", "")) + " " +
                str(item.get("request", ""))).lower()
        if "gmail" in blob:
            return item
    return None


def _gmail_proposal_is_stub(item):
    """Applied Gmail proposals #5/#7/#8 only added core/gmail.py
    containing 'import os' - no Gmail code at all. A proposal
    whose files carry real Gmail/OAuth code is not a stub."""
    if not item:
        return True
    files = item.get("files") or []
    blob = "\n".join(str(f.get("content", ""))
                     for f in files if isinstance(f, dict)).lower()
    if any(w in blob for w in ("googleapiclient", "oauth",
                               "credentials", "gmail.googleapis",
                               "imaplib", "smtplib")):
        return False
    return len(blob.strip()) < 200


def _gmail_truth(lang, item):
    """The honest Gmail state; never claim access/integration."""
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    if item and item.get("status") == "applied" \
            and _gmail_proposal_is_stub(item):
        return pick(
            "Proposal #%d apply වෙලා තිබුණත්, හැදිලා තියෙන්නේ "
            "පොඩි stub file එකක් විතරයි — ඇත්ත Gmail code එක "
            "නැහැ. ඒ නිසා මට තාම Gmail බලන්න/කියවන්න/යවන්න "
            "බැහැ, Gmail access මුකුත් නැහැ." % item.get("id"),
            "Proposal #%d apply wela thibbath, hadila thiyenne "
            "podi stub file ekak witharai — aththa Gmail code "
            "eka na. E nisa mata thama Gmail balanna/kiyawanna/"
            "yawanna ba, Gmail access mukuth na."
            % item.get("id"),
            "Proposal #%d is applied, but all it added was a "
            "small stub file — there is no real Gmail code. So "
            "I still cannot read or send Gmail, and I have no "
            "Gmail access at all." % item.get("id"))
    if item and item.get("status") == "pending":
        return pick(
            "Gmail proposal #%d තාම pending, ඒ නිසා මට තාම "
            "Gmail access නැහැ, Gmail බලන්න/යවන්න බැහැ."
            % item.get("id"),
            "Gmail proposal #%d thama pending, e nisa mata "
            "thama Gmail access na, Gmail balanna/yawanna ba."
            % item.get("id"),
            "Gmail proposal #%d is still pending, so I have no "
            "Gmail access yet and cannot read or send Gmail."
            % item.get("id"))
    if item and item.get("status") == "applied":
        return pick(
            "Proposal #%d apply වෙලා තියෙනවා, ඒත් OAuth setup "
            "එක ඉවර වෙනකම් මට Gmail access ලැබෙන්නේ නැහැ."
            % item.get("id"),
            "Proposal #%d apply wela thiyenawa, eth OAuth setup "
            "eka iwara wenakan mata Gmail access labenne na."
            % item.get("id"),
            "Proposal #%d is applied, but I get no Gmail access "
            "until the OAuth setup is finished."
            % item.get("id"))
    return pick(
        "තාම Gmail integration එකක් හදලා නැහැ. මට Gmail "
        "access නැහැ, Gmail බලන්න/කියවන්න/යවන්න බැහැ.",
        "Thama Gmail integration ekak hadala na. Mata Gmail "
        "access na, Gmail balanna/kiyawanna/yawanna ba.",
        "No Gmail integration has been built yet. I have no "
        "Gmail access and cannot read or send Gmail.")


def _gmail_context_reply(lang, lower):
    """Gmail/API/full-access follow-ups, answered honestly.

    Screenshot 2027-01-02: "Ithin api eka oya set karaganna.",
    "Eka karata passe oyata full access eka enawada?", "Ow
    danna.", then "Ithin kalin hadapu ekenwath thama wadak une
    nane?" - JARVIS dumped history/proposal/facts instead of
    admitting the applied Gmail proposal was only a stub with
    no integration and no access. These phrases are answered
    locally from real proposal state, never by the API brain
    inventing access, and never with a history dump."""
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    cmd = lower.strip().strip(".!?…").strip()
    if cmd.startswith(("igena ganna", "learn", "uththare")):
        return None
    item = _latest_gmail_proposal()
    recent = " ".join(
        str(t.get("user", "")) + " " + str(t.get("jarvis", ""))
        for t in memory.all_history()[-6:]).lower()
    recent_gmail = ("gmail" in recent or "oauth" in recent
                    or "full access" in recent
                    or ("api" in recent and "set" in recent))
    explicit = ("gmail" in cmd or "oauth" in cmd
                or "full access" in cmd
                or bool(re.search(r"\b(email|inbox)\b", cmd))
                or bool(re.search(r"\bapi\b.*\b(set|setup)\b",
                                  cmd)))
    context = explicit or recent_gmail or item is not None
    if not context:
        return None
    # A request to BUILD a gmail tool/proposal is a feature
    # request, not a status question - leave it to proposals.
    building = bool(re.search(
        r"\b(tool|feature|proposal)\b.*\b(add|hadanna)\b|"
        r"\b(add|hadanna)\b.*\b(tool|feature|proposal)\b", cmd))
    full_access = "full access" in cmd
    api_set = bool(re.search(
        r"\b(api|oauth|gmail|eka)\b.*\bset\s*(kara)?ganna\b|"
        r"\bset\s*(kara)?ganna\b.*\b(api|oauth|gmail)\b|"
        r"\b(api|oauth)\s+eka\s+set\b", cmd)) and (
            explicit or recent_gmail or "api" in cmd)
    ow_danna = bool(re.match(
        r"(ow|hari|yes)\s+(eka\s+)?danna(ko)?$", cmd)) \
        and recent_gmail
    no_work = bool(re.search(
        r"wadak?\s+une\s+(na|nane|nadda)|wadak\s+na\b|"
        r"wada\s+(karanne|karane)\s+(na|nadda|naththe)|"
        r"hadapu\s+eken|thama\s+wadak|ekenwath", cmd))
    # "gmail check karanna" / "email balanna" / "balala
    # kiyanna" / "oauth setup eka iwara da" must route the
    # same as "gmail balanna" (live v2.1: they fell through
    # to "therenne na" while other wordings answered).
    gmail_status = bool(re.search(r"\b(gmail|email|inbox)\b",
                                  cmd)) and bool(re.search(
        r"access|wada|set|api|oauth|connect|login|check|open|"
        r"thiyenawada|puluwanda|balanna|balala|balapan|"
        r"kiyawanna|yawanna|ewanna|read|send", cmd))
    oauth_status = bool(re.search(
        r"\b(oauth|api|gmail)\b.*\b(set|setup)\b.*"
        r"\b(welada|da|iwara|complete|ready|hari da)\b|"
        r"\b(oauth|api)\b.*\b(iwara|complete|ready)\b", cmd))
    # A draft/write request is not a Gmail check.
    drafting = bool(re.search(
        r"\b(draft|liyanna|hadanna|write)\b", cmd)) and not \
        bool(re.search(r"check|balanna|balala|puluwanda", cmd))
    if drafting:
        return None
    if building and not (full_access or no_work):
        return None
    if not (full_access or api_set or ow_danna or no_work
            or gmail_status or oauth_status):
        return None
    if no_work and not (explicit or recent_gmail
                        or item is not None):
        return None
    truth = _gmail_truth(lang, item)
    oauth_next = pick(
        "Gmail වැඩ කරන්න නම් ඇත්ත integration එක හදලා "
        "Google OAuth consent setup එක කරන්න ඕනේ; ඒක Rocky "
        "එක්ක කරන්න ඕනේ, chat එකේ password/key එවන්න එපා.",
        "Gmail wada karanna nam aththa integration eka hadala "
        "Google OAuth consent setup eka karanna one; eka Rocky "
        "ekka karanna one, chat eke password/key ewanna epa.",
        "For Gmail to work, the real integration must be built "
        "and the Google OAuth consent setup done with Rocky; "
        "never send a password or key in chat.")
    if oauth_status and not api_set:
        return truth + " " + oauth_next
    if full_access:
        return pick(
            "නැහැ Dulanjan, full access එකක් එන්නේ නැහැ. Setup "
            "කළත් ලැබෙන්නේ ඔබ Google consent එකෙන් allow කරන "
            "scope එක විතරයි (read-only නම් කියවන්න විතරයි); "
            "ඔබේ password එකවත් full account access එකවත් මට "
            "එන්නේ නැහැ. දැන් නම් %s" % truth,
            "Na Dulanjan, full access ekak enne na. Setup "
            "kalath labenne oya Google consent eken allow "
            "karana scope eka witharai (read-only nam "
            "kiyawanna witharai); oyage password ekawath full "
            "account access ekawath mata enne na. Dan nam %s"
            % truth,
            "No Dulanjan, full access does not come with it. "
            "Even after setup I would only get the scope you "
            "allow in the Google consent (read-only means "
            "reading only); your password and full account "
            "access never come to me. Right now, %s" % truth)
    if api_set or ow_danna:
        return pick(
            "හරි Dulanjan, ඒත් මට තනියම API එක set කරගන්න "
            "බැහැ. Google OAuth consent එක ඔබ දෙන්න ඕනේ, "
            "credentials secure විදියට server environment එකේ "
            "දාන්න ඕනේ — chat එකේ password/key එවන්න එපා. "
            "ඇත්ත Gmail code එකත් හදන්න ඕනේ, ඒ setup එක Rocky "
            "එක්ක කරන්න ඕනේ. %s" % truth,
            "Hari Dulanjan, eth mata thaniyama API eka set "
            "karaganna ba. Google OAuth consent eka oya denna "
            "one, credentials secure widiyata server "
            "environment eke danna one — chat eke password/key "
            "ewanna epa. Aththa Gmail code ekath hadanna one, "
            "e setup eka Rocky ekka karanna one. %s" % truth,
            "Alright Dulanjan, but I cannot set up the API by "
            "myself. You must give the Google OAuth consent and "
            "the credentials go securely into the server "
            "environment — never send a password or key in "
            "chat. The real Gmail code also has to be built, "
            "so that setup is done with Rocky. %s" % truth)
    if no_work:
        return pick(
            "ඔව් Dulanjan, ඇත්ත ඒකයි — සමාවෙන්න. %s Proposal "
            "එක apply වුණා කියලා Gmail වැඩ කරනවා කියලා "
            "හිතන්න එපා, ඒක ඇත්ත නෙවෙයි. ඇත්ත integration එක "
            "හදලා OAuth setup එක කළාම විතරයි Gmail වැඩ "
            "කරන්නේ." % truth,
            "Ow Dulanjan, aththa ekai — samawenna. %s Proposal "
            "eka apply una kiyala Gmail wada karanawa kiyala "
            "hithanna epa, eka aththa newei. Aththa integration "
            "eka hadala OAuth setup eka kalama witharai Gmail "
            "wada karanne." % truth,
            "Yes Dulanjan, that is the truth — sorry. %s Do "
            "not take the applied proposal to mean Gmail "
            "works; it does not. Gmail will only work once "
            "the real integration is built and the OAuth "
            "setup is done." % truth)
    return truth + " " + oauth_next


def _proposal_command_reply(lang, lower):
    """Proposal list/allow/reject in Dulanjan's own wordings.

    2027-01-02: Gmail proposals #7/#8 stayed pending after he
    allowed them. Only the exact "proposal <n> allow karanna"
    matched; "allow karanna proposal 7", "proposal 7 ekata allow
    karanna", "7 allow karanna", "proposal dekama allow karanna",
    "ow allow karanna" and status questions all fell through to
    the API brain, which cannot approve anything. This runs
    early, before recall/follow-up/API routing. Questions about
    a past allow ("ai allow une naththe") get real status, never
    a fresh approval."""
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    cmd = lower.strip().strip(".!?…").strip()
    cmd = cmd.replace("allow කරන්න", "allow karanna")
    cmd = cmd.replace("අනුමත කරන්න", "allow karanna")
    cmd = cmd.replace("balannako", "balanna").replace(
        "penwanna", "balanna")
    has_proposal = "proposal" in cmd
    approve_verb = bool(re.search(
        r"\b(allow|approve|anumatha)\b", cmd))
    reject_verb = bool(re.search(
        r"\b(epa|reject|cancel)\b|එපා", cmd))
    # Past-tense / why questions: explain real status (applied
    # means the allow DID work), never decide again. The bare
    # "ai allow une naththe" (no "proposal" word) is the same
    # question; action/kali allows are a different topic.
    if (approve_verb or reject_verb) and not re.search(
            r"\b(action|kali|job)\b", cmd) and re.search(
            r"une naththe|wenne naththe|allow kala|allow kare|"
            r"allow une|allow wenne", cmd):
        ids = [int(n) for n in re.findall(r"#?(\d+)", cmd)]
        return _allow_why_reply(lang, ids)
    if has_proposal and (approve_verb or reject_verb) and re.search(
            r"\bai\b|mokada une|status", cmd):
        return _proposals_list_reply(lang)
    # Pending list: filter to pending only, say "mukuth na"
    # when none - never dump applied/rejected ones.
    if "pending" in cmd and not re.search(
            r"\b(action|kali|job|document|reminder)s?\b", cmd) and \
            (has_proposal or re.search(
                r"monawada|monada|thiyenawada|balanna|list", cmd)):
        return _pending_proposals_reply(lang)
    if has_proposal and not approve_verb and not reject_verb and \
            re.search(r"balanna|status|monawada|monada|list|"
                      r"pending|thiyenawada|kohomada|penna", cmd):
        view = re.search(r"proposal\s+#?(\d+)", cmd)
        if view and "balanna" in cmd:
            proposal = proposals.get_proposal(int(view.group(1)))
            if proposal is None:
                return pick("ඒ අංකයේ proposal එකක් නැහැ.",
                            "E ankaye proposal ekak na.",
                            "There is no proposal with that number.")
            return proposals.summary_text(proposal, lang)
        return _proposals_list_reply(lang)
    if not approve_verb and not reject_verb:
        return None
    # Bare "allow"/"ow allow karanna" only means a proposal when
    # one is actually pending; otherwise leave it to normal chat.
    pending = proposals.pending_proposals()
    bare = bool(re.match(
        r"(ow\s+|hari\s+|yes\s+)?(allow|approve)(\s+karanna)?"
        r"(\s+please)?$", cmd))
    if not has_proposal and not bare and not re.match(
            r"#?\d+\s+(eka\s+|ekata\s+)?"
            r"(allow|approve|epa|reject)\b", cmd):
        return None
    if bare and not pending:
        # "Ow allow karanna" with nothing pending (latest
        # already applied): explain that, offer nothing again.
        # With no proposals at all it may mean something else.
        if proposals.all_proposals():
            return _no_pending_proposals_reply(lang)
        return None
    ids = [int(n) for n in re.findall(r"#?(\d+)", cmd)]
    if re.search(r"\b(dekama|okkoma|all|both)\b", cmd):
        ids = [p["id"] for p in pending]
        if not ids:
            return _no_pending_proposals_reply(lang)
    if not ids:
        if len(pending) == 1:
            ids = [pending[0]["id"]]
        elif pending:
            return pick(
                "Pending proposals: %s. Koi ekada allow karanne? "
                "'proposal <ankaya> allow karanna' hari "
                "'proposal okkoma allow karanna' kiyanna."
                % ", ".join("#%d" % p["id"] for p in pending),
                "Pending proposals: %s. Koi ekada allow karanne? "
                "'proposal <ankaya> allow karanna' hari "
                "'proposal okkoma allow karanna' kiyanna."
                % ", ".join("#%d" % p["id"] for p in pending),
                "Pending proposals: %s. Which one? Say "
                "'proposal <number> allow karanna' or "
                "'proposal okkoma allow karanna'."
                % ", ".join("#%d" % p["id"] for p in pending))
        else:
            return _no_pending_proposals_reply(lang)
    replies = []
    for pid in dict.fromkeys(ids):  # dedupe, keep order
        replies.append(
            proposals.reject_proposal(pid, lang) if reject_verb
            and not approve_verb
            else proposals.approve_proposal(pid, lang))
    return "\n".join(replies)


def _proposals_list_reply(lang):
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    items = proposals.all_proposals()
    if not items:
        return pick(
            "Proposals මුකුත් නැහැ. අලුත් feature එකක් ඕනේ නම් "
            "කියන්න, මම proposal එකක් හදලා ඔබේ approval එකට "
            "පෙන්නන්නම්.",
            "Proposals mukuth na. Aluth feature ekak one nam "
            "kiyanna, mama proposal ekak hadala oyage approval "
            "ekata pennannam.",
            "No proposals yet. Ask for a new feature and I'll "
            "create a proposal for your approval.")
    header = pick("Code proposals:\n", "Code proposals:\n",
                  "Code proposals:\n")
    lines = []
    for item in items[-10:]:
        lines.append("#%d [%s] %s" % (item.get("id"),
                                      item.get("status"),
                                      item.get("title", "")))
    if not any(i.get("status") == "pending" for i in items):
        return header + "\n".join(lines)
    footer = pick(
        "\nPending එකක් බලන්න page එකේ card එක බලන්න, නැත්නම් "
        "'proposal <අංකය> allow karanna' / 'proposal <අංකය> epa' "
        "කියන්න.",
        "\nPending ekak balanna page eke card eka balanna, "
        "nathnam 'proposal <ankaya> allow karanna' / 'proposal "
        "<ankaya> epa' kiyanna.",
        "\nReview pending ones on the page card, or say 'proposal "
        "<number> allow karanna' / 'proposal <number> epa'.")
    return header + "\n".join(lines) + footer


_FEATURE_PATTERNS = (
    # "photo tool ekak add karanna", "tool ekak add karaganna"
    r"\b(tool|feature|option|function|plugin)\b.*\b(add|hadanna|hadala|දාන්න|එකතු)",
    r"\b(add|hadanna|hadala|දාන්න)\b.*\b(tool|feature|option|function|plugin)\b",
    r"(tool|feature|option|function|plugin) (එක|එකක්).*(හදන්න|දාන්න|එකතු)",
    r"(හදන්න|දාන්න).*(tool|feature|option|function|plugin)",
    # "photo hadanna puluwan widiyata hadanna / puluwan wenna hadanna"
    r"puluwan (widiyata|wenna) hadanna",
    r"පුළුවන් (විදියට|වෙන්න) හදන්න",
    # "oyage code eka update karanna", "code eka oyama hadaganna"
    r"code eka.*(update|hadaganna|wenas karanna)",
    r"(oyama|thaniyama).*(add karaganna|hadaganna|update karaganna)",
    r"ඔයාගේ code එක.*(update|හදාගන්න|වෙනස්)",
    # English
    r"\badd (a |an |the )?.*(tool|feature|option)\b",
    r"\bupdate your (own )?code\b",
)


def _is_feature_request(lower):
    if any(re.search(p, lower) for p in _FEATURE_PATTERNS):
        return True
    # "Ow, eka hadanna" right after JARVIS suggested a tool/feature:
    # the suggestion is in history, so treat the yes as the request.
    if re.match(r"(ow|hari|yes|ඔව්|හරි)\b.*\b(hadanna|add karanna|හදන්න)\b", lower):
        history = memory.all_history()
        if history:
            # History turns store the reply under "jarvis"
            # (memory.add_history), not "reply".
            last = str(history[-1].get("jarvis", "") or
                       history[-1].get("reply", "")).lower()
            if any(w in last for w in ("tool", "feature", "proposal")):
                return True
    return False


def _feature_request_reply(lang, request):
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    try:
        proposal = proposals.generate_proposal(request, lang)
    except proposals.ProposalError as exc:
        return pick(
            "Proposal එක හදන්න බැරි වුණා: %s" % exc,
            "Proposal eka hadanna bari una: %s" % exc,
            "Could not create the proposal: %s" % exc)
    return proposals.summary_text(proposal, lang)


# --- resume: "kalin karapu eka nawatha patanganna" -----------------------
# Dulanjan, 2026-12-26: "Kalin kathakarapu eke thiyenne eka nawatha
# patanganna." JARVIS asked what to do and suggested a Wi-Fi tool
# instead of recalling the previous topic. History is permanent, so
# a resume request must never fall through to the API brain guessing:
# find the last substantive topic in history and continue THAT.
_RESUME_PATTERNS = (
    r"(kalin|kalinma)\b.*(patanganna|patangamu|patan ganna|"
    r"patan gamu|continue|idiri karanna|karagena yanna)",
    r"(nawatha|apahu|ayeth|aayeth)\b.*(patanganna|patangamu|"
    r"patan ganna|patan gamu|continue)",
    r"(patanganna|patangamu|patan ganna)\b.*(kalin|nawatha|apahu)",
    r"kalin (karapu|kathakarapu|katha karapu) eka\b",
    r"\bcontinue\b.*\b(karanna|ekata|that|it|please)\b",
    r"^continue[.!?]*$",
    r"where (did|were) we (leave|left)",
    r"(කලින්|නැවත|ආපහු).*(පටන් ගන්න|පටන් ගමු|ඉදිරියට)",
    r"කලින් (කරපු|කතා කරපු) එක",
)

_TRIVIAL_TURNS = {
    "ow", "hari", "hodai", "hondai", "sthuthi", "ayubowan", "hello",
    "hi", "hey", "bye", "ok", "okay", "yes", "no", "epa", "udaw",
    "help", "welawa", "time", "dinaya", "date", "status", "diagnose",
    "privacy", "model", "history", "history balanna",
    "proposals balanna", "proposal balanna",
    "ඔව්", "හරි", "ආයුබෝවන්", "උදව්",
}


def _is_resume_request(lower):
    # "kalin katha kale mokakda?" / "...balanna" is recall/view,
    # not resume - unless he also says patanganna.
    if "patanganna" not in lower and "patan ganna" not in lower \
            and "පටන් ගන්න" not in lower and any(
                w in lower for w in ("mokakda", "mokadda", "balanna",
                                     "මොකක්ද", "බලන්න")):
        return False
    return any(re.search(p, lower) for p in _RESUME_PATTERNS)


def _last_substantive_turn():
    """Newest history turn worth resuming, or None.

    Skips greetings, acks, commands, proposal approve/reject/list
    and earlier resume/recall turns - the topic is what Dulanjan
    actually asked about before those.
    """
    for turn in reversed(memory.all_history()):
        user = str(turn.get("user", "")).strip()
        lower = user.lower().strip(".!?…").strip()
        if not lower or lower in _TRIVIAL_TURNS:
            continue
        if _is_resume_request(lower):
            continue
        if re.match(r"proposal\s+#?\d+", lower):
            continue
        if _is_recall_request(lower):
            continue
        if any(p in lower for p in (
                "kalin katha kale", "history balanna",
                "history makanna", "proposals balanna")):
            continue
        if len(lower.split()) < 3 and not _is_feature_request(lower):
            continue
        return turn
    return None


def _resume_reply(lang):
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    turn = _last_substantive_turn()
    if turn is None:
        return pick(
            "අපි කලින් කතා කරපු දෙයක් history එකේ නැහැ තාම. "
            "මොකක්ද පටන් ගන්න ඕනේ කියන්න.",
            "Api kalin katha karapu deyak history eke na thama. "
            "Mokakda patan ganna one kiyanna.",
            "There's no previous topic in my history yet. "
            "Tell me what to start.")
    topic = _short(turn.get("user", ""), 200)
    recall = pick(
        "හරි, මතකයි. අපි කලින් කතා කළේ මේ ගැන: \"%s\". "
        "එතනින් නැවත පටන් ගන්නවා." % topic,
        "Hari, mathakai. Api kalin katha kale me gana: \"%s\". "
        "Ethen nawatha patan gannawa." % topic,
        "I remember. We were talking about: \"%s\". "
        "Continuing from there." % topic)
    # Feature topic: continue it for real - a pending proposal for
    # it if one exists, otherwise create the real proposal now.
    if _is_feature_request(topic.lower()):
        topic_words = set(re.findall(r"[a-z]+", topic.lower()))
        for item in proposals.pending_proposals():
            item_words = set(re.findall(
                r"[a-z]+",
                (str(item.get("title", "")) + " " +
                 str(item.get("request", ""))).lower()))
            if topic_words & item_words - {
                    "tool", "eka", "ekak", "add", "karanna", "hadanna"}:
                return recall + "\n" + pick(
                    "ඒකට Proposal #%d දැනටමත් pending තියෙනවා. "
                    "Page එකේ card එක බලලා approve කරන්න, නැත්නම් "
                    "'proposal %d allow karanna' කියන්න."
                    % (item.get("id"), item.get("id")),
                    "Ekata Proposal #%d danatamath pending thiyenawa. "
                    "Page eke card eka balala approve karanna, "
                    "nathnam 'proposal %d allow karanna' kiyanna."
                    % (item.get("id"), item.get("id")),
                    "Proposal #%d for that is already pending. "
                    "Review the card on the page, or say 'proposal "
                    "%d allow karanna'."
                    % (item.get("id"), item.get("id")))
        return recall + "\n" + _feature_request_reply(lang, topic)
    # Conversation topic: let the API brain continue it with the
    # topic named explicitly (history context goes with it), but
    # the recall line above is ours, so it can never sound like
    # JARVIS forgot. Offline: summarize where we left off.
    if model.api_configured():
        reply, _note = model.try_generate(
            "Kalin katha karapu eka nawatha patanganna. Api "
            "nawathune me gana: Dulanjan kiwwe \"%s\", mama kiwwe "
            "\"%s\". Ethen idan continue karanna. Mokakda karanne "
            "kiyala ahannepa, kalin topic eka mathaka na wage "
            "katha karannepa."
            % (topic, _short(turn.get("jarvis", ""), 300)), lang)
        if reply:
            return recall + "\n" + reply
    return recall + "\n" + pick(
        "මම අන්තිමට කිව්වේ: \"%s\"\nඑතනින් ඉදිරියට යමු - ඊළඟට "
        "මොකක්ද කරන්න ඕනේ?" % _short(turn.get("jarvis", ""), 300),
        "Mama anthimata kiwwe: \"%s\"\nEthen idiriyata yamu - "
        "ilagata mokakda karanna one?"
        % _short(turn.get("jarvis", ""), 300),
        "I last said: \"%s\"\nLet's continue from there - what "
        "next?" % _short(turn.get("jarvis", ""), 300))


def _looks_like_question(text):
    lower = text.strip().lower()
    if lower.endswith("?"):
        return True
    return any(w in lower for w in _QUESTION_WORDS)


_TRANSLATIONS = {
    "ayubowan": ("ආයුබෝවන්", "hello / welcome"),
    "hello": ("ආයුබෝවන්", "hello"),
    "hi": ("හායි", "hi"),
    "sthuthi": ("ස්තුතියි", "thank you"),
    "thank you": ("ස්තුතියි", "thank you"),
    "good morning": ("සුබ උදෑසනක්", "good morning"),
    "suba udasanak": ("සුබ උදෑසනක්", "good morning"),
    "good night": ("සුබ රාත්‍රියක්", "good night"),
    "parissamin inna": ("පරිස්සමින් ඉන්න", "take care / stay safe"),
    "kohomada": ("කොහොමද", "how are you"),
    "how are you": ("කොහොමද", "how are you"),
    "bye": ("ආයුබෝවන්, පරිස්සමින් ඉන්න", "goodbye"),
}


def _translation_reply(lang, text, lower):
    """Common phrase translation, before greeting/thanks hijack."""
    if not any(w in lower for w in ("translate", "english walin",
                                     "sinhala walin", "meaning",
                                     "kiyane kohomada",
                                     "kiyane mokakda")):
        return None
    quoted = re.search(r"['\"]([^'\"]+)['\"]", text)
    phrase = quoted.group(1).strip().lower() if quoted else None
    if not phrase:
        for key in sorted(_TRANSLATIONS, key=len, reverse=True):
            if key in lower:
                phrase = key
                break
    if not phrase or phrase not in _TRANSLATIONS:
        return language.pick(
            lang, "ඒ වචනයේ තේරුම මම තාම දන්නේ නැහැ.",
            "E wachanaye theruma mama thama danne na.",
            "I don't know that translation yet.")
    si, en = _TRANSLATIONS[phrase]
    if "english" in lower or "meaning" in lower:
        return "'%s' english walin: %s." % (phrase, en)
    singlish = {"ayubowan": "ayubowan", "sthuthi": "sthuthi",
                "suba udasanak": "suba udasanak",
                "parissamin inna": "parissamin inna",
                "kohomada": "kohomada"}.get(phrase)
    if singlish:
        return "'%s' sinhala walin: %s (%s)." % (phrase, si, singlish)
    return "'%s' sinhala walin: %s." % (phrase, si)


def _personal_reply(lang, lower):
    """Questions about Dulanjan himself - facts/defaults, no search."""
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    if lower.strip(".!? ") in ("mama kawda", "who am i",
                                "oyata mata mathakada",
                                "oyata mathakada",
                                "oyata mama mathakada",
                                "mathakada",
                                "do you remember me",
                                "ඔයාට මතකද", "ඔයාට මාව මතකද"):
        return pick("ඔබ Dulanjan, මගේ අයිතිකරු. මට ඔබව මතකයි.",
                    "Oya Dulanjan, mage aithikaru. Mata oyawa mathakai.",
                    "You are Dulanjan, my owner. I remember you.")
    if "mama inne koheda" in lower or "mama koheda inne" in lower:
        _, city = _fact_lookup("city")
        place = city or "Dubai"
        return pick("ඔබ ඉන්නේ %s වල." % place,
                    "Oya inne %s wala." % place,
                    "You are in %s." % place)
    if "mama wada karanne koheda" in lower or \
            "mama wada karana thana" in lower:
        for key in ("wada karana thana", "job", "workplace"):
            _, value = _fact_lookup(key)
            if value:
                return pick("ඔබ වැඩ කරන්නේ %s." % value,
                            "Oya wada karanne %s." % value,
                            "You work at %s." % value)
        return pick("ඔබ වැඩ කරන තැන මම තාම දන්නේ නැහැ.",
                    "Oya wada karana thana mama thama danne na.",
                    "I don't know where you work yet.")
    return None


def _followup_reply(lang, lower):
    """Vague follow-ups: repeat/explain last reply, ack confusion."""
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    if any(p in lower for p in ("ayeth kiyanna", "ayeth kiyannako",
                                 "repeat", "thawa wisthara")):
        history = memory.all_history()
        for turn in reversed(history):
            reply = str(turn.get("jarvis", "")).strip()
            if reply and not reply.startswith(
                    ("Hari, ayeth kiyannam", "හරි, ආයෙත් කියන්නම්",
                     "Sure, again")):
                return pick("හරි, ආයෙත් කියන්නම්:\n%s" % reply,
                            "Hari, ayeth kiyannam:\n%s" % reply,
                            "Sure, again:\n%s" % reply)
        return pick("ආයෙත් කියන්න දෙයක් තාම නැහැ.",
                    "Ayeth kiyanna deyak thama na.",
                    "There is nothing to repeat yet.")
    if any(p in lower for p in ("mata therune na", "therune na",
                                 "pahadili karanna", "slow wa")):
        return pick(
            "කමක් නැහැ. මම සරලව කියන්නම්: මොකක්ද තේරුණේ නැත්තේ "
            "කියලා කියන්න, නැත්නම් 'උදව්' කියලා බලන්න.",
            "Kamak na. Mama saralawa kiyannam: mokakda therune "
            "naththe kiyala kiyanna, nathnam 'udaw' kiyala balanna.",
            "No problem. Tell me which part was unclear and "
            "I'll explain it simply.")
    # Photo READ vs GENERATE must never be confused: reading an
    # uploaded photo works (+ button); generating/editing a new
    # photo does not yet. Answer locally so the API brain cannot
    # claim either the wrong way. "photo tool ekak hadanna" is a
    # feature request (proposal), not a generate request.
    if any(w in lower for w in ("photo", "image", "picture",
                                 "පින්තූර")) \
            and "tool" not in lower:
        generate = any(p in lower for p in (
            "hadanna", "hadala denna", "hadala dennako",
            "generate", "create karanna", "draw", "edit",
            "wenas karanna", "හදන්න", "අඳින්න", "වෙනස් කරන්න"))
        read = any(p in lower for p in (
            "read", "kiyawanna", "balanna", "balala", "wisthara",
            "dunnoth", "penwanna", "danna puluwanda", "upload",
            "කියවන්න", "බලන්න", "විස්තර"))
        if generate:
            return pick(
                "තාම බැහැ photo/image එකක් හදන්න, generate කරන්න "
                "හරි edit කරන්න. මට පුළුවන් ඔබ දාන photo එකක් "
                "කියවලා විස්තර කියන්න විතරයි (+ button එකෙන් "
                "දාන්න). Photo හදන tool එකක් ඕනේ නම් 'photo "
                "tool එකක් හදන්න' කියන්න, මම proposal එකක් "
                "හදලා ඔබේ approval එකට පෙන්වන්නම්.",
                "Thama ba photo/image ekak hadanna, generate "
                "karanna hari edit karanna. Mata puluwan oya dana "
                "photo ekak kiyawala wisthara kiyanna witharai "
                "(+ button eken danna). Photo hadana tool ekak "
                "one nam 'photo tool ekak hadanna' kiyanna, mama "
                "proposal ekak hadala oyage approval ekata "
                "pennannam.",
                "I can't generate or edit photos/images yet. I can "
                "only read a photo you upload (+ button) and "
                "describe it. Say 'photo tool ekak hadanna' and "
                "I'll make a proposal for your approval.")
        if read:
            return pick(
                "ඔව්, පුළුවන් photo එකක් කියවන්න. යට තියෙන + "
                "button එක ඔබලා photo එක දාන්න, මම එකේ තියෙන "
                "දේවල් කියවන්නම්. හැබැයි අලුත් photo එකක් හදන්න "
                "/ generate කරන්න තාම බැහැ.",
                "Ow, puluwan photo ekak kiyawanna. Yata thiyena "
                "+ button eka obala photo eka danna, mama eke "
                "thiyena dewal kiyawannam. Habai aluth photo ekak "
                "hadanna / generate karanna thama ba.",
                "Yes, I can read a photo. Tap the + button below "
                "and upload it; I'll describe what's in it. I "
                "can't generate a new photo yet.")
    if lower.strip(".!? ") in ("mata aluth feature ekak one",
                                "aluth feature ekak one"):
        return pick("හරි, මොන feature එකද ඕනේ? කියන්න, මම "
                    "proposal එකක් හදන්නම්.",
                    "Hari, mona feature ekada one? Kiyanna, mama "
                    "proposal ekak hadannam.",
                    "Okay, which feature do you want? Tell me and "
                    "I'll make a proposal.")
    return None


def _language_switch_target(text, lower):
    """Explicit reply-language switch, or None.

    Interface-test bug: "Sinhala walin kiyanna" / "English walin
    kiyanna" hit the translation table and answered "E wachanaye
    theruma mama thama danne na." It is a language switch, not a
    word to translate - unless a quoted/known phrase is present
    ("ayubowan english walin kiyanna" stays a translation).
    """
    if "'" in text or '"' in text:
        return None
    if any(key in lower for key in _TRANSLATIONS
           if key not in ("hello", "hi", "bye")):
        return None
    verb = any(w in lower for w in (
        "kiyanna", "kiyannako", "katha karanna", "uththara denna",
        "reply", "speak", "talk", "කියන්න", "කතා කරන්න"))
    if "singlish" in lower and verb:
        return language.SINGLISH
    if ("sinhala walin" in lower or "sinhala script" in lower
            or "සිංහලෙන්" in lower or "සිංහල වලින්" in lower) and verb:
        return language.SINHALA
    if ("english walin" in lower or "in english" in lower
            or "speak english" in lower) and verb:
        return language.ENGLISH
    if lower.strip(".!? ") in ("sinhala walin", "සිංහලෙන්"):
        return language.SINHALA
    if lower.strip(".!? ") == "english walin":
        return language.ENGLISH
    if lower.strip(".!? ") == "singlish walin":
        return language.SINGLISH
    return None


def _api_memory_reply(lang, lower):
    """'API eka ain kaloth memory nathi wenawada?' - local truth."""
    if "api" not in lower:
        return None
    if not any(w in lower for w in (
            "ain", "remove", "nathuwa", "nathi", "without")):
        return None
    if not any(w in lower for w in (
            "memory", "mathaka", "history", "katha", "igena")):
        return None
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    return pick(
        "නැහැ, memory එක නැති වෙන්නේ නැහැ. API එක කියන්නේ brain "
        "එක විතරයි; ඔබේ facts, උගන්නපු දේවල්, notes, reminders "
        "සහ අපේ කතා history එක JARVIS ගේම permanent memory එකේ "
        "තියෙනවා. API එක අයින් කළොත් smart කතාව නවතිනවා, ඒත් "
        "memory එක එහෙමම තියෙනවා, මුල ඉඳන් පටන් ගන්න ඕනේ නැහැ.",
        "Na, memory eka nathi wenne na. API eka kiyanne brain "
        "eka witharai; oyage facts, ugannapu dewal, notes, "
        "reminders saha ape katha history eka JARVIS gema "
        "permanent memory eke thiyenawa. API eka ain kaloth "
        "smart kathawa nawathinawa, eth memory eka ehemama "
        "thiyenawa, mula idan patan ganna one na.",
        "No, the memory is not erased. The API is only the "
        "brain; your facts, taught answers, notes, reminders "
        "and our conversation history live in JARVIS's own "
        "permanent memory. Removing the API stops the smart "
        "conversation, but the memory stays - no starting over.")


_REMINDER_TIME_ONLY = {
    "heta", "ada", "dan", "tomorrow", "today", "later", "passe",
    "udeta", "hawasa", "rata", "reminder", "ekak", "mata",
}


def _reminder_ask_reply(lang, context=""):
    """Reminder asked with no subject: ask, don't save empty."""
    memory.set_pending_reminder(context)
    memory.set_preference("awaiting_reminder", "1")
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    when = (" (%s)" % context) if context else ""
    return pick(
        "හරි, මොකක්ද මතක් කරන්න ඕනේ%s? කියන්න, මම reminder එක "
        "දාන්නම්." % when,
        "Hari, mokakda mathak karanna one%s? Kiyanna, mama "
        "reminder eka dannam." % when,
        "Okay - what should I remind you about%s? Tell me and "
        "I'll save the reminder." % when)


def _strip_help_prefix(text):
    """'mata udaw karanna me caption eka hadanna' -> the task.

    "udaw" alone is the help command, but "udaw karanna <task>"
    is a request to DO the task - returning the HELP list (or
    the capabilities list) hijacks it. Returns the remaining
    task text, or None when there is no specific task.
    """
    match = re.match(
        r"(?:mata\s+)?(?:poddak\s+)?udaw(?:wak)?\s+"
        r"(?:karanna puluwanda|karannako|karanna|karala|one|"
        r"karanna one)\s+(?:mata\s+)?(.+)$",
        text.strip(), re.IGNORECASE | re.DOTALL)
    if not match:
        match = re.match(
            r"udaw\s+karanna\s+puluwanda\s+mata\s+(.+)$",
            text.strip(), re.IGNORECASE | re.DOTALL)
    if not match:
        return None
    task = match.group(1).strip()
    # Generic remainder ("mata udaw karanna puluwanda" with the
    # puluwanda consumed differently) is still just help.
    if task.lower().strip(".!? ") in {
            "puluwanda", "mata", "ekak", "deyak"}:
        return None
    return task


def _price_reply(lang, text, lower):
    """Price questions: search a named item, never invent.

    "Dubai wala iPhone price eka kiyada" / "phone ekaka mila
    kiyada" used to fall through the API to the teach fallback
    when the API errored. A named item is searched; a bare
    "meka kiyada" asks which item (JARVIS cannot see it).
    """
    if not re.search(r"\b(mila|price|ganan|keeyada|kiyada|"
                     r"how much)\b|මිල|කීයද", lower):
        return None
    if not re.search(r"\b(mila|price|ganan)\b|මිල", lower) and \
            not re.match(r"(meka|meeka|eka|meeke|meke)\s+"
                         r"(kiyada|keeyada)\b", lower):
        return None  # "welawa kiyada" etc. are not prices
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    item = re.sub(
        r"\b(mata|udaw|karanna|karannako|balanna|kiyanna|"
        r"puluwanda|mila|price|ganan|eka|eke|ekaka|kiyada|"
        r"keeyada|how|much|is|the|of|wala|dan|please)\b",
        " ", lower)
    item = " ".join(item.split()).strip(" ?.!")
    if item in ("", "meka", "meeka", "meeke", "meke", "eka",
                "deya", "baduwak", "item ekak"):
        return pick(
            "කොයි බඩුවේ මිලද? නම හරි model එක හරි කියන්න, "
            "මම internet එකෙන් හොයලා කියන්නම්. බඩුව මට "
            "පේන්නේ නැති නිසා මිල හිතලා කියන්නේ නැහැ.",
            "Koi baduwe milada? Nama hari model eka hari "
            "kiyanna, mama internet eken hoyala kiyannam. "
            "Baduwa mata penne nathi nisa mila hithala "
            "kiyanne na.",
            "Which item's price? Tell me its name or model "
            "and I'll look it up online. I can't see the "
            "item, so I won't guess a price.")
    found = _search_reply(lang, item + " price")
    if found:
        return found
    return pick(
        "'%s' එකේ හරි මිල internet එකෙන් තහවුරු කරගන්න "
        "බැරි වුණා. Shop එකයි model එකයි කිව්වොත් ආයෙත් "
        "හොයන්නම්; මිල හිතලා කියන්නේ නැහැ." % item,
        "'%s' eke hari mila internet eken thahawuru "
        "karaganna bari una. Shop ekai model ekai kiwwoth "
        "ayeth hoyannam; mila hithala kiyanne na." % item,
        "I couldn't confirm the price of '%s' online. "
        "Tell me the shop and model and I'll search again; "
        "I won't guess a price." % item)


def _everyday_reply(lang, lower):
    """Everyday kalin/heta statements, answered as statements.

    These contain command keywords but are conversation:
    acknowledging them (and offering a reminder) beats the
    teach fallback when the API brain is down, and beats a
    history/weather hijack when it is up.
    """
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    if "mata mathaka na" in lower or "mata mathaka naha" in lower:
        return pick(
            "කමක් නැහැ. ඕනේ නම් 'කලින් මොනවද කළේ' කියලා "
            "අහන්න, මම history එක බලලා කියන්නම්.",
            "Kamak na. One nam 'kalin monada kare' kiyala "
            "ahanna, mama history eka balala kiyannam.",
            "No problem. Ask 'what did we do before' and "
            "I'll check our history.")
    if re.search(r"\bsthuthi\s+kiyanna\s+one\b", lower):
        return pick(
            "හරි, මෙහෙම කියන්න පුළුවන්: 'ඔයා කරපු උදව්වට "
            "බොහොම ස්තුතියි, මට ඒක ගොඩක් වටිනවා.'",
            "Hari, mehema kiyanna puluwan: 'Oya karapu "
            "udawwata bohoma sthuthi, mata eka godak "
            "watinawa.'",
            "You could say: 'Thank you so much for your "
            "help, it means a lot to me.'")
    if re.match(r"kalin\b.*\bwage\b", lower) and not re.search(
            r"\b(caption|poem|sindu|kathawak|hadanna|liyanna|"
            r"weather|welawa|dinaya|kohomada|kiyada)\b",
            lower):
        return pick(
            "හරි, කලින් වගේම කරමු. මතක තියාගන්න ඕනේ නම් "
            "'මතක කරන්න ...' කියලා කියන්න, reminder එකක් "
            "දාන්නම්.",
            "Hari, kalin wagema karamu. Mathaka thiyaganna "
            "one nam 'mathak karanna ...' kiyala kiyanna, "
            "reminder ekak dannam.",
            "Okay, let's do it like before. If you want a "
            "reminder, say 'remind me ...'.")
    if re.search(r"\bheta\b.*\bcall karanna\b", lower):
        return pick(
            "මට phone call කරන්න බැහැ, ඒත් හෙට මතක කරන්න "
            "reminder එකක් දාන්න පුළුවන්: 'මතක් කරන්න හෙට "
            "උදේට call කරන්න' කියලා කියන්න.",
            "Mata phone call karanna ba, eth heta mathak "
            "karanna reminder ekak danna puluwan: 'mathak "
            "karanna heta udeta call karanna' kiyala "
            "kiyanna.",
            "I can't make phone calls, but I can save a "
            "reminder for tomorrow: say 'remind me to call "
            "tomorrow morning'.")
    if re.match(r"heta\s+(enna puluwanda|oyata enna)", lower):
        return pick(
            "මට ඇත්තටම එන්න බැහැ, මම ඉන්නේ phone එකෙයි "
            "cloud එකෙයි. ඒත් මෙහෙන්ම ඕනේ වෙලාවක කතා "
            "කරන්න පුළුවන්.",
            "Mata aththatama enna ba, mama inne phone "
            "ekei cloud ekei. Eth mehenma one welawaka "
            "katha karanna puluwan.",
            "I can't physically come; I live in your "
            "phone and the cloud. But you can talk to me "
            "here any time.")
    if re.match(r"heta\s+(mata|mama)\b.*"
                r"\b(thiyenawa|yanawa|one|innawa|wada)\b",
                lower) and "?" not in lower and not re.search(
                r"\b(mokada|monada|monawada|kohomada|kiyada|"
                r"puluwanda)\b", lower):
        return pick(
            "හරි, ඒක හෙටට තියෙන දෙයක් විදිහට ගත්තා. "
            "මතක තියාගන්න ඕනේ නම් 'මතක් කරන්න හෙට ...' "
            "කියලා කියන්න, reminder එකක් දාන්නම්.",
            "Hari, eka hetata thiyena deyak widihata "
            "gaththa. Mathaka thiyaganna one nam 'mathak "
            "karanna heta ...' kiyala kiyanna, reminder "
            "ekak dannam.",
            "Okay, noted as something for tomorrow. If "
            "you want a reminder, say 'remind me "
            "tomorrow ...'.")
    return None



def _batch_everyday_reply(lang, lower):
    """Recipe/exercise/WiFi-password/birthday requests.

    Interface-test batch (2026-12-27): these ordinary requests
    fell through an unavailable API brain to the teach fallback.
    Answer locally and honestly in all three languages; a WiFi
    password is never invented or extracted.
    """
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    if re.search(r"\b(wifi|wi-fi)\b", lower) and re.search(
            r"\b(password|passcode)\b|මුරපද", lower):
        return pick(
            "ඔබේ WiFi password එක මම දන්නේ නැහැ, හිතලා කියන්නෙත් "
            "නැහැ. Router එකේ ලේබලය බලන්න, නැත්නම් WiFi අයිතිකරුගෙන් "
            "අහන්න. දැනටමත් සම්බන්ධ වෙලා තියෙන ඔබේම phone එකේ "
            "WiFi settings වලින් සමහර වෙලාවට බලන්න පුළුවන්.",
            "Oyage WiFi password eka mama danne na, hithala "
            "kiyanneth na. Router eke label eka balanna, nathnam "
            "WiFi aithikarugen ahanna. Danatamath connect wela "
            "thiyena oyagema phone eke WiFi settings walin samahara "
            "welawata balanna puluwan.",
            "I don't know your WiFi password and I won't guess it. "
            "Check the router label or ask the WiFi owner. On your "
            "own phone that is already connected, WiFi settings "
            "can sometimes show it.")
    if re.search(r"\b(gym|workout|exercise)\b.*\b(kalin|before)\b.*"
                 r"\b(kanna|kana|kaama|kama|food|eat)\b", lower) \
            or re.search(r"\b(kanna|eat)\b.*\b(gym|workout|exercise)\b"
                         r".*\b(kalin|before)\b", lower) \
            or re.search(r"(gym|ව්‍යායාම).*කලින්.*(කන්න|කෑම)",
                         lower):
        return pick(
            "Gym යන්න කලින් මෙහෙම කන්න:\n"
            "- පැය 1-1.5කට කලින්: කෙසෙල් ගෙඩියක් + oats, නැත්නම් "
            "බත් ටිකක් + බිත්තරයක්/චිකන් ටිකක්.\n"
            "- විනාඩි 30කට අඩු නම්: කෙසෙල් ගෙඩියක් හරි රටඉඳි "
            "කීපයක් හරි විතරක් කන්න.\n"
            "- වතුර බොන්න. තෙල් වැඩි, බර කෑම gym එකට කලින් "
            "කන්න එපා, බඩට අමාරු වෙන්න පුළුවන්.\n"
            "Gym එකෙන් පස්සේ protein තියෙන කෑමක් (බිත්තර, "
            "චිකන්, කිරි) කන්න.",
            "Gym yanna kalin mehema kanna:\n"
            "- Paya 1-1.5kata kalin: kesel gediyak + oats, "
            "nathnam bath tikak + biththarayak/chicken tikak.\n"
            "- Winadi 30kata adu nam: kesel gediyak hari "
            "rataidi keepayak hari witharak kanna.\n"
            "- Wathura bonna. Thel wadi, bara kaama gym ekata "
            "kalin kanna epa, badata amarui wenna puluwan.\n"
            "Gym eken passe protein thiyena kaamak (biththara, "
            "chicken, kiri) kanna.",
            "Before the gym, eat like this:\n"
            "- 1-1.5 hours before: a banana + oats, or some "
            "rice + an egg / a little chicken.\n"
            "- Under 30 minutes before: just a banana or a "
            "few dates.\n"
            "- Drink water. Avoid heavy, oily food right "
            "before training; it can upset your stomach.\n"
            "After the gym, eat something with protein "
            "(eggs, chicken or milk).")
    if "tool" in lower or "feature" in lower:
        return None
    if re.search(r"\b(recipe|resipi)\b|වට්ටෝරුව", lower):
        return pick(
            "ලේසි බිත්තර බත් recipe එකක්:\n"
            "1. බත් කෝප්ප 2ක්, බිත්තර 2ක්, කපාගත් ළූණු, සුදුළූණු, "
            "එළවළු ටිකක් සහ සෝයා සෝස් මේස හැන්දක් ගන්න.\n"
            "2. තෙල් ටිකක් රත් කර බිත්තර scramble කරලා අයින් කරන්න.\n"
            "3. එම පෑන් එකේ ළූණු, සුදුළූණු සහ එළවළු විනාඩි 3ක් බදින්න.\n"
            "4. බත්, සෝයා සෝස්, ලුණු සහ ගම්මිරිස් දාලා හොඳින් මිශ්‍ර කරන්න.\n"
            "5. බිත්තර ආයෙත් දාලා විනාඩියක් රත් කරලා කන්න.\n"
            "වෙන කෑමක recipe එකක් ඕනේ නම් කෑමේ නම කියන්න.",
            "Lesi biththara bath recipe ekak:\n"
            "1. Bath koppa 2k, biththara 2k, kapagath luunu, "
            "suduluunu, elawalu tikak saha soya sauce mesa handak "
            "ganna.\n"
            "2. Thel tikak rath kara biththara scramble karala "
            "ayin karanna.\n"
            "3. Ema pan eke luunu, suduluunu saha elawalu winadi "
            "3k badinna.\n"
            "4. Bath, soya sauce, lunu saha gammiris dala hodin "
            "mishra karanna.\n"
            "5. Biththara ayeth dala winadiyak rath karala kanna.\n"
            "Wena kaamaka recipe ekak one nam kaame nama kiyanna.",
            "An easy egg fried-rice recipe:\n"
            "1. Take 2 cups cooked rice, 2 eggs, chopped onion, "
            "garlic, some vegetables and 1 tablespoon soy sauce.\n"
            "2. Heat a little oil, scramble the eggs and set aside.\n"
            "3. Fry the onion, garlic and vegetables for 3 minutes.\n"
            "4. Add rice, soy sauce, salt and pepper; mix well.\n"
            "5. Return the eggs, heat for 1 minute and serve.\n"
            "Tell me another dish if you want a different recipe.")
    if re.search(r"\b(exercise|workout)\b.*\b(plan|routine)\b|"
                 r"\b(plan|routine)\b.*\b(exercise|workout)\b|"
                 r"ව්‍යායාම සැලැස්ම", lower):
        return pick(
            "සරල සතියේ exercise plan එකක්:\n"
            "- සඳුදා: push-ups 3×8, squats 3×12, plank තත්පර 30×3\n"
            "- අඟහරුවාදා: විනාඩි 20ක් ඇවිදින්න\n"
            "- බදාදා: rows/backpack rows 3×10, lunges 3×8, "
            "glute bridge 3×12\n"
            "- බ්‍රහස්පතින්දා: විවේකය හෝ සැහැල්ලු stretching\n"
            "- සිකුරාදා: push-ups, squats සහ plank නැවත කරන්න\n"
            "- සෙනසුරාදා: විනාඩි 20-30ක් ඇවිදින්න\n"
            "- ඉරිදා: විවේකය\n"
            "වේදනාවක් එනවා නම් නවත්තන්න. අමාරු නම් reps අඩු කරන්න; "
            "ලේසි නම් ටිකෙන් ටික වැඩි කරන්න.",
            "Sarala sathiye exercise plan ekak:\n"
            "- Sanduda: push-ups 3x8, squats 3x12, plank "
            "thathpara 30x3\n"
            "- Angaharuwada: winadi 20k awidinna\n"
            "- Badada: backpack rows 3x10, lunges 3x8, "
            "glute bridge 3x12\n"
            "- Brahaspathinda: rest hari light stretching\n"
            "- Sikurada: push-ups, squats saha plank nawatha "
            "karanna\n"
            "- Senasurada: winadi 20-30k awidinna\n"
            "- Irida: rest\n"
            "Wedanawak enawa nam nawaththanna. Amarui nam reps adu "
            "karanna; lesi nam tiken tika wadi karanna.",
            "A simple weekly exercise plan:\n"
            "- Monday: push-ups 3x8, squats 3x12, plank 30s x3\n"
            "- Tuesday: walk for 20 minutes\n"
            "- Wednesday: backpack rows 3x10, lunges 3x8, "
            "glute bridge 3x12\n"
            "- Thursday: rest or light stretching\n"
            "- Friday: repeat push-ups, squats and plank\n"
            "- Saturday: walk for 20-30 minutes\n"
            "- Sunday: rest\n"
            "Stop if something hurts. Reduce reps if it is hard; "
            "increase gradually if it is easy.")
    if re.search(r"\bbirthday\b.*\b(wish|message)\b|"
                 r"\b(wish|message)\b.*\bbirthday\b|"
                 r"උපන්දින.*සුබ පැතුම", lower):
        return pick(
            "මෙන්න birthday wish එකක්:\n"
            "\"සුබ උපන්දිනයක් වේවා! 🎂 ඔබේ අලුත් අවුරුද්ද සතුට, "
            "සෞඛ්‍යය සහ ඔබ හීන දකින හැම සාර්ථකත්වයක්ම ලැබෙන "
            "අවුරුද්දක් වේවා.\"\n"
            "කාටද කියලා කිව්වොත් නම දාලා තවත් ලස්සනට හදලා දෙන්නම්.",
            "Menna birthday wish ekak:\n"
            "\"Suba upandinayak wewa! 🎂 Oyage aluth awurudda "
            "sathuta, saukya saha oya heena dakina hama "
            "sarthakathwayakma labena awuruddak wewa.\"\n"
            "Katada kiyala kiwwoth nama dala thawath lassanata "
            "hadala dennam.",
            "Here is a birthday wish:\n"
            "\"Happy birthday! 🎂 May your new year bring you "
            "happiness, good health and every success you dream "
            "of.\"\n"
            "Tell me who it is for and I'll personalise it with "
            "their name.")
    return None


def _career_visa_topic(lower):
    """Job-search / interview / visa topic, or None.

    These are conversation, not commands: "mata job ekak
    hoyanna" was hijacked by the "... hoyanna" internet-search
    suffix, and "interview tips" / "visa gana kiyanna" fell
    through an unavailable API brain to the teach fallback
    (interface-test batch, 2026-12-27). Kali jobs, feature/tool
    proposals and fact recall ("mage job eka mokakda") are not
    this topic.
    """
    if "kali" in lower or "tool" in lower or "feature" in lower:
        return None
    if re.search(r"\binterview\b|සම්මුඛ", lower):
        return "interview"
    if re.search(r"\bvisa\b|වීසා", lower):
        return "visa"
    if re.search(r"\b(job|jobs|vacancy|vacancies|rakiya|rakia)\b|"
                 r"රැකියා|රැකියාව", lower) and re.search(
            r"\b(hoyanna|hoyala|hoyala denna|one|gana|kohomada|"
            r"balanna|apply|udaw|ekak|vacancy|vacancies)\b|"
            r"හොය|කොහොමද|ඕනේ", lower):
        return "job"
    if re.search(r"\bwada\s+(hoyanna|hoyala)\b", lower):
        return "job"
    return None


def _career_visa_reply(lang, lower):
    """Local job/interview/visa help when the API brain is down.

    Honest limits: no live vacancies, no applying for him, no
    invented visa fees/rules - official sources decide those.
    """
    topic = _career_visa_topic(lower)
    if topic is None:
        return None
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    if topic == "interview":
        return pick(
            "Interview tips:\n"
            "1. Company එකයි job එකයි ගැන කලින් හොයලා බලන්න.\n"
            "2. 'ඔබ ගැන කියන්න' ප්‍රශ්නයට විනාඩි 1ක උත්තරයක් "
            "practice කරන්න - experience, skills, ඇයි මේ job එක "
            "ඕනේ කියලා.\n"
            "3. CV copies සහ passport/ID copies අරන් යන්න. "
            "වෙලාවට කලින් යන්න, පිළිවෙළට අඳින්න.\n"
            "4. දන්නේ නැති දෙයක් ඇහුවොත් බොරු කියන්න එපා; "
            "ඉගෙන ගන්න කැමතියි කියලා කියන්න.\n"
            "5. අන්තිමට ඔබත් ප්‍රශ්නයක් අහන්න - වැඩ වෙලාව, "
            "training, salary date වගේ දේවල්.\n"
            "ඕනේ නම් මම ඔබත් එක්ක mock interview එකක් "
            "practice කරන්නම්.",
            "Interview tips:\n"
            "1. Company ekai job ekai gana kalin hoyala balanna.\n"
            "2. 'Oya gana kiyanna' prashneta winadi 1ka "
            "uththarayak practice karanna - experience, skills, "
            "ai me job eka one kiyala.\n"
            "3. CV copies saha passport/ID copies aran yanna. "
            "Welawata kalin yanna, piliwelata andinna.\n"
            "4. Danne nathi deyak ahuwoth boru kiyanna epa; "
            "igena ganna kamathi kiyala kiyanna.\n"
            "5. Anthimata oyath prashnayak ahanna - wada welawa, "
            "training, salary date wage dewal.\n"
            "One nam mama oyath ekka mock interview ekak "
            "practice karannam.",
            "Interview tips:\n"
            "1. Research the company and the job first.\n"
            "2. Practise a 1-minute answer to 'tell me about "
            "yourself' - experience, skills, why this job.\n"
            "3. Take CV copies and passport/ID copies. Arrive "
            "early and dress neatly.\n"
            "4. If you don't know something, don't lie; say you "
            "are willing to learn.\n"
            "5. Ask a question at the end - working hours, "
            "training, salary date.\n"
            "If you want, I can practise a mock interview "
            "with you.")
    if topic == "visa":
        return pick(
            "Visa ගැන මූලික දේවල්:\n"
            "- Visit visa: කෙටි කාලයකට ඉන්න, වැඩ කරන්න බැහැ.\n"
            "- Work/residence visa: employer/sponsor හරහා; UAE නම් "
            "medical සහ Emirates ID වගේ steps තියෙනවා.\n"
            "- සාමාන්‍යයෙන් ඕනේ documents: passport, photo, "
            "sponsor/employer documents.\n"
            "Rules සහ fees වෙනස් වෙන්න පුළුවන්, ඒ නිසා apply "
            "කරන්න කලින් නිල government site එකෙන් හරි sponsor "
            "ගෙන් හරි confirm කරන්න. Unofficial කෙනෙක්ට සල්ලි "
            "දීලා visa ගන්න යන්න එපා, බොරු documents දාන්නත් එපා.\n"
            "මට කියන්න: මොන රටටද, visit ද work ද? එතකොට හරි "
            "steps ටික කියන්නම්.",
            "Visa gana mulika dewal:\n"
            "- Visit visa: keti kalayakata inna, wada karanna ba.\n"
            "- Work/residence visa: employer/sponsor haraha; UAE "
            "nam medical saha Emirates ID wage steps thiyenawa.\n"
            "- Samanyayen one documents: passport, photo, "
            "sponsor/employer documents.\n"
            "Rules saha fees wenas wenna puluwan, e nisa apply "
            "karanna kalin official government site eken hari "
            "sponsor gen hari confirm karanna. Unofficial "
            "kenekta salli deela visa ganna yanna epa, boru "
            "documents dannath epa.\n"
            "Mata kiyanna: mona ratatada, visit da work da? "
            "Ethakota hari steps tika kiyannam.",
            "Visa basics:\n"
            "- Visit visa: a short stay; you cannot work on it.\n"
            "- Work/residence visa: through an employer/sponsor; "
            "in the UAE there are steps like a medical and an "
            "Emirates ID.\n"
            "- Documents usually needed: passport, photo, "
            "sponsor/employer documents.\n"
            "Rules and fees can change, so confirm on the "
            "official government site or with the sponsor before "
            "applying. Don't pay an unofficial person for a "
            "visa, and don't submit false documents.\n"
            "Tell me: which country, visit or work? Then I'll "
            "give you the right steps.")
    return pick(
        "Job එකක් හොයන්න මෙහෙම කරන්න:\n"
        "1. CV එක update කරන්න - experience, skills, phone/email "
        "හරියට දාන්න.\n"
        "2. Indeed, LinkedIn, Bayt, GulfTalent වගේ site වල ඔබේ "
        "field එකට apply කරන්න. Company එකේ ඇත්ත website එකත් "
        "බලන්න.\n"
        "3. එකම CV එක හැම තැනටම යවන්නේ නැතුව, job එකට "
        "ගැලපෙන විදියට පොඩ්ඩක් වෙනස් කරන්න.\n"
        "4. Interview එකට කලින් company එක ගැන හොයලා බලන්න.\n"
        "පරිස්සම් වෙන්න: job එකක් දෙන්නම් කියලා කලින් සල්ලි "
        "ගෙවන්න කියන අයට සල්ලි ගෙවන්න එපා, passport original "
        "එක දෙන්නත් එපා.\n"
        "Live vacancies බලන්න මට බැහැ - site වල අලුත්ම ඒවා "
        "බලන්න ඕනේ. මට කියන්න: මොන වගේ job එකක්ද ඕනේ, "
        "කොහෙ රටකද? CV එකයි apply කරන විදියයි හදලා දෙන්න "
        "මම උදව් කරන්නම්.",
        "Job ekak hoyanna mehema karanna:\n"
        "1. CV eka update karanna - experience, skills, "
        "phone/email hariyata danna.\n"
        "2. Indeed, LinkedIn, Bayt, GulfTalent wage site wala "
        "oyage field ekata apply karanna. Company eke aththa "
        "website ekath balanna.\n"
        "3. Ekama CV eka hama thanatama yawanne nathuwa, job "
        "ekata galapena widiyata poddak wenas karanna.\n"
        "4. Interview ekata kalin company eka gana hoyala "
        "balanna.\n"
        "Parissam wenna: job ekak dennam kiyala kalin salli "
        "gewanna kiyana ayata salli gewanna epa, passport "
        "original eka dennath epa.\n"
        "Live vacancies balanna mata ba - site wala aluthma "
        "ewa balanna one. Mata kiyanna: mona wage job ekakda "
        "one, kohe ratakada? CV ekai apply karana widiyai "
        "hadala denna mama udaw karannam.",
        "To find a job, do this:\n"
        "1. Update your CV - experience, skills, correct "
        "phone/email.\n"
        "2. Apply in your field on sites like Indeed, "
        "LinkedIn, Bayt and GulfTalent. Check the company's "
        "real website too.\n"
        "3. Don't send the same CV everywhere; adjust it a "
        "little for each job.\n"
        "4. Research the company before the interview.\n"
        "Be careful: never pay money upfront to someone "
        "promising a job, and don't hand over your original "
        "passport.\n"
        "I can't see live vacancies - check the newest ones "
        "on those sites. Tell me: what kind of job, in which "
        "country? I'll help with your CV and how to apply.")


_DESIGN_SERVICE_RE = re.compile(
    r"\b(design|logo|poster|banner|flyer|photo frame|frame|mug|"
    r"t-?shirt|business card|visiting card|artwork)\b|"
    r"ඩිසයින්|ලෝගෝ|පෝස්ටර්|ෆ්‍රේම්")


def _design_price_reply(lang, lower):
    """Design-service price: quote guidance, not a web search.

    "design ekaka price eka kiyada" / "logo design mila" was
    hijacked by _price_reply, which web-searched "design price"
    as if it were a shop product and answered with irrelevant
    results or "shop ekai model ekai kiyanna". A design price
    is Dulanjan's own quote: it depends on the work, so explain
    the factors and ask for the details instead of inventing
    a figure. A draft request mentioning price is not this.
    """
    if re.search(r"\b(draft|message|reply|caption)\b", lower):
        return None
    if not _DESIGN_SERVICE_RE.search(lower):
        return None
    if not re.search(
            r"\b(price|mila|ganan|kiyada|keeyada|kochchara|"
            r"charge|rate|how much|cost)\b|මිල|කීයද|කොච්චර",
            lower):
        return None
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    return pick(
        "Design එකකට එකම price එකක් නැහැ - ඒක වැඩේ අනුව "
        "වෙනස් වෙනවා:\n"
        "- මොන වගේ design එකක්ද (logo / poster / photo frame / "
        "mug / T-shirt)\n"
        "- Size එක සහ print කරනවද, digital විතරද\n"
        "- කොච්චර අමාරුද, revisions කීයක් දෙනවද\n"
        "- කොච්චර ඉක්මනට ඕනේද, delivery තියෙනවද\n"
        "මේ විස්තර ටික කිව්වොත්, customer ට කියන්න හරි "
        "quote එකක් හදලා දෙන්නම්. හිතලා ගාණක් කියන්නේ නැහැ.",
        "Design ekakata ekama price ekak na - eka wade anuwa "
        "wenas wenawa:\n"
        "- Mona wage design ekakda (logo / poster / photo "
        "frame / mug / T-shirt)\n"
        "- Size eka saha print karanawada, digital witharada\n"
        "- Kochchara amaruda, revisions kiyak denawada\n"
        "- Kochchara ikmanata oneda, delivery thiyenawada\n"
        "Me wisthara tika kiwwoth, customer ta kiyanna hari "
        "quote ekak hadala dennam. Hithala ganak kiyanne na.",
        "There is no single price for a design - it depends "
        "on the work:\n"
        "- What kind of design (logo / poster / photo frame / "
        "mug / T-shirt)\n"
        "- Size, and print or digital only\n"
        "- How complex it is and how many revisions\n"
        "- How urgent it is, and whether delivery is needed\n"
        "Tell me those details and I'll draft a fair quote "
        "for the customer. I won't invent a figure.")


def _is_bare_customer_message(lower):
    """Exact bare ask: "customer message" (no verb, no topic).

    Dulanjan typed just that in the interface and got only a
    clarifying question / teach fallback, even though a ready
    default draft exists. Only the bare noun phrase (with the
    usual "mata ... ekak (one)" wrapping) counts - questions
    or statements about a customer message ("customer message
    eka mokakda?", "... balanna", "... awa") must not create
    a draft card.
    """
    cmd = lower.strip().strip(".!?…").strip()
    return bool(re.match(
        r"^(?:mata\s+)?(?:customer|client)\s+"
        r"(?:message|reply|msg)(?:\s+ekak)?(?:\s+one)?$",
        cmd))


def _default_draft_topic(lower):
    """Customer/YouTube/Facebook/TikTok draft ask, or None.

    Bare asks ("facebook post ekak draft karanna", "tiktok
    caption ekak hadanna") carry no topic, so the API brain
    either errored or asked for one and the teach fallback
    answered. Tool/feature/proposal asks are not drafts.
    """
    if re.search(r"\b(tool|feature|proposal|plugin)\b", lower):
        return None
    if _is_bare_customer_message(lower):
        return "customer"
    if not re.search(
            r"\b(draft|hadanna|hadala|liyanna|denna|write|make|"
            r"create)\b|හදන්න|ලියන්න", lower):
        return None
    if re.search(r"\b(customer|client|grahakaya)\b|ග්‍රාහක",
                 lower) and re.search(
            r"\b(message|reply|msg)\b|පණිවිඩ", lower):
        return "customer"
    if re.search(r"\b(youtube|yt)\b", lower) and re.search(
            r"\b(title|description|desc|caption|script|video)\b",
            lower):
        return "youtube"
    if re.search(r"\b(tiktok|tik tok)\b", lower) and re.search(
            r"\b(caption|script|video|post)\b", lower):
        return "tiktok"
    if re.search(r"\b(facebook|fb)\b", lower) and re.search(
            r"\b(post|caption)\b", lower):
        return "facebook"
    if re.search(r"\bcustomer\b", lower):
        return "customer"
    return None


def _default_draft_reply(lang, lower):
    """A ready default draft as a pending approval action.

    Used only when the API brain could not draft one itself
    (down / no key), so a topic-specific API draft still wins.
    The draft is stored pending like any Stage 3 action:
    nothing is published or sent without Dulanjan's approval.
    Placeholders ([...]) mark what he fills in; a topic from
    him gets a personalised version instead.
    """
    topic = _default_draft_topic(lower)
    if topic is None:
        return None
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    if topic == "customer":
        kind, title, target = "message", "Customer message", "Customer"
        content = pick(
            "ආයුබෝවන්! DHK Graphic එකට message කළාට ස්තුතියි. 🙏\n"
            "ඔබට ඕනේ design එක ගැන මේ විස්තර ටික එවන්න:\n"
            "1. මොන වගේ design එකක්ද (logo / photo frame / mug / "
            "T-shirt / poster)\n"
            "2. Size එක සහ දාන්න ඕනේ photo/text එක\n"
            "3. කවදා වෙනකොට ඕනේද\n"
            "විස්තර ලැබුණාම price එකයි ඉවර වෙන දවසයි කියලා "
            "confirm කරන්නම්.",
            "Ayubowan! DHK Graphic ekata message kalata "
            "sthuthi. 🙏\n"
            "Oyata one design eka gana me wisthara tika ewanna:\n"
            "1. Mona wage design ekakda (logo / photo frame / "
            "mug / T-shirt / poster)\n"
            "2. Size eka saha danna one photo/text eka\n"
            "3. Kawada wenakota oneda\n"
            "Wisthara labunama price ekai iwara wena dawasai "
            "kiyala confirm karannam.",
            "Hello! Thank you for messaging DHK Graphic. 🙏\n"
            "Please send these details about your design:\n"
            "1. What kind of design (logo / photo frame / mug / "
            "T-shirt / poster)\n"
            "2. The size and the photo/text to include\n"
            "3. When you need it by\n"
            "Once I have the details I'll confirm the price "
            "and the completion date.")
    elif topic == "youtube":
        kind, title, target = "message", "YouTube title + description", "YouTube"
        content = pick(
            "Title options:\n"
            "1. [Video topic එක] - සම්පූර්ණ විස්තරය\n"
            "2. මේක බලන්න කලින් දැනගන්න ඕනේ දේවල් | [topic]\n"
            "3. [topic] ලේසියෙන්ම කරන විදිය\n\n"
            "Description:\n"
            "ආයුබෝවන්! මේ video එකේ [topic එක ගැන විස්තරය].\n"
            "අලුත් videos බලන්න channel එක subscribe කරන්න, "
            "bell එකත් ඔබන්න. 🔔\n"
            "ඔබේ අදහස comment එකකින් කියන්න 👇\n"
            "#DHKGraphic #SriLanka #[topic]",
            "Title options:\n"
            "1. [Video topic eka] - sampurna wistharaya\n"
            "2. Meka balanna kalin danaganna one dewal | [topic]\n"
            "3. [topic] lesiyenma karana widiya\n\n"
            "Description:\n"
            "Ayubowan! Me video eke [topic eka gana wistharaya].\n"
            "Aluth videos balanna channel eka subscribe karanna, "
            "bell ekath obanna. 🔔\n"
            "Oyage adahasa comment ekakin kiyanna 👇\n"
            "#DHKGraphic #SriLanka #[topic]",
            "Title options:\n"
            "1. [Video topic] - full details\n"
            "2. What to know before you watch | [topic]\n"
            "3. How to do [topic] the easy way\n\n"
            "Description:\n"
            "Hello! In this video, [what the video covers].\n"
            "Subscribe and tap the bell for new videos. 🔔\n"
            "Tell me your thoughts in a comment 👇\n"
            "#DHKGraphic #SriLanka #[topic]")
    elif topic == "tiktok":
        kind, title, target = "message", "TikTok caption", "TikTok"
        content = pick(
            "මේක දැක්කම ඔයාටත් මෙහෙම හිතුණද? 👀\n"
            "[Video එක ගැන එක වාක්‍යයක්]\n"
            "ඔයාගේ අදහස comment එකකින් කියන්න 👇\n"
            "#fyp #srilanka #dhkgraphic #viral",
            "Meka dakkama oyatath mehema hithunada? 👀\n"
            "[Video eka gana eka wakyayak]\n"
            "Oyage adahasa comment ekakin kiyanna 👇\n"
            "#fyp #srilanka #dhkgraphic #viral",
            "Did this make you feel the same way? 👀\n"
            "[One sentence about the video]\n"
            "Tell me your thoughts in a comment 👇\n"
            "#fyp #srilanka #dhkgraphic #viral")
    else:  # facebook
        kind, title, target = "facebook_post", "Facebook post", "Facebook"
        content = pick(
            "සමහර දවස් වලට හිතට දැනෙන්නේ, කවුරුත් අපිව "
            "තේරුම් ගන්නේ නැහැ කියලා. ඒත් මතක තියාගන්න - "
            "ඔයාගේ වටිනාකම තීරණය වෙන්නේ අනිත් අයගේ "
            "අදහස් වලින් නෙවෙයි. ❤️\n"
            "ඔයාටත් මෙහෙම හිතිලා තියෙනවද? Comment එකකින් "
            "කියන්න 👇\n"
            "#MythicalHeart #HeartTouchingWords",
            "Samahara dawas walata hithata danenne, kawuruth "
            "apiwa therum ganne na kiyala. Eth mathaka "
            "thiyaganna - oyage watinakama theeranaya wenne "
            "anith ayage adahas walin newei. ❤️\n"
            "Oyatath mehema hithila thiyenawada? Comment "
            "ekakin kiyanna 👇\n"
            "#MythicalHeart #HeartTouchingWords",
            "Some days it feels like nobody understands us. "
            "But remember - your worth is not decided by "
            "other people's opinions. ❤️\n"
            "Have you ever felt this way? Tell me in a "
            "comment 👇\n"
            "#MythicalHeart #HeartTouchingWords")
    # Same default asked twice reuses the pending card instead
    # of stacking duplicates.
    for existing in actions.all_actions():
        if existing.get("status") == "pending_approval" and \
                existing.get("title") == title and \
                existing.get("content") == content:
            action = existing
            break
    else:
        action = actions.create_action(kind, title, content, target)
    return actions.summary_text(action, lang) + "\n" + pick(
        "Topic එකක් කිව්වොත් ඒකටම හදලා දෙන්නම්.",
        "Topic ekak kiwwoth ekatama hadala dennam.",
        "Tell me a topic and I'll tailor it.")


def handle(command):
    """Run one command and return JARVIS's reply. Returns 'EXIT' to quit."""
    text = (command or "").strip()
    lower = text.lower()
    lang = language.detect(text)
    # Explicit switch wins and sticks: "English walin kiyanna"
    # means reply in English from now, until he switches back.
    switch = _language_switch_target(text, lower)
    if switch:
        memory.set_preference("language", switch)
        if switch == language.SINHALA:
            return ("හරි, දැන් ඉඳන් මම සිංහලෙන් උත්තර දෙන්නම්. "
                    "ආයෙත් මාරු කරන්න ඕනේ නම් 'Singlish walin "
                    "kiyanna' කියන්න.")
        if switch == language.ENGLISH:
            return ("Okay, I'll reply in English from now. "
                    "Say 'Singlish walin kiyanna' to switch back.")
        return ("Hari, dan idan mama Singlish walin uththara "
                "dennam. Wena bashawak one nam 'English walin "
                "kiyanna' hari 'Sinhala walin kiyanna' hari "
                "kiyanna.")
    preferred = memory.get_preference("language", "")
    if preferred in (language.SINHALA, language.SINGLISH,
                     language.ENGLISH):
        lang = preferred
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    # Proposal decisions first: an allow must never reach the
    # API brain (it cannot approve) or a follow-up/recall hijack.
    proposal_reply = _proposal_command_reply(lang, lower)
    if proposal_reply is not None:
        return proposal_reply
    # Gmail stub/access honesty before recall/API: an applied
    # stub proposal must never sound like working Gmail.
    gmail_reply = _gmail_context_reply(lang, lower)
    if gmail_reply is not None:
        return gmail_reply
    # "mata udaw karanna <task>" - do the task, not HELP list.
    task = _strip_help_prefix(text)
    if task:
        return handle(task)
    reply = _api_memory_reply(lang, lower)
    if reply:
        return reply
    # A reminder was asked with no subject; this message is it.
    pending = memory.pending_reminder()
    if pending is not None and memory.get_preference(
            "awaiting_reminder", ""):
        memory.set_preference("awaiting_reminder", "")
        memory.clear_pending_reminder()
        if text and not _looks_like_question(text) and lower not in {
                "udaw", "help", "welawa", "welawa kiyada", "status",
                "reminders", "reminders balanna", "epa", "cancel"}:
            subject = (pending + " " + text).strip() \
                if pending else text
            memory.add_reminder(subject)
            return pick(
                "හරි, reminder එක දැම්මා: %s. 'reminders' කියලා "
                "බලන්න." % subject,
                "Hari, reminder eka damma: %s. 'reminders' kiyala "
                "balanna." % subject,
                "Reminder saved: %s. Type 'reminders' to see "
                "them." % subject)

    if not text or not re.search(r"[\w\u0d80-\u0dff]", text):
        return pick("ඔව්? 'උදව්' කියලා type කරන්න.",
                    "Ow? 'udaw' kiyala type karanna.",
                    "Yes? Type 'help' to see what I can do.")
    if lower in {"exit", "quit", "nawaththanna", "නවත්තන්න"}:
        return "EXIT"
    if lower in {"help", "udaw", "උදව්", "udawwak"}:
        return HELP[lang]
    if lower in {"time", "welawa", "වෙලාව", "dan welawa kiyada",
                 "welawa kiyada", "දැන් වෙලාව කීයද"}:
        return _time_reply(lang)
    if lower in {"date", "dinaya", "දිනය", "ada dinaya", "අද දිනය",
                 "ada kawadda"}:
        return _date_reply(lang)
    tor_reply = _tor_command_reply(lang, text, lower)
    if tor_reply is not None:
        return tor_reply
    if _is_sim_code_followup(lower):
        return sim_tracker.why_code_cannot(lang)
    if ("sim" in lower and ("phone" in lower or "hoyanna" in lower)) or "phone eka hoyanna" in lower:
        return sim_tracker.locate_phone(lang)
    if lower.strip(".!?…") in {"wifi", "wifi status", "wi-fi",
                                "wi-fi status"}:
        result = wifi.status()
        return pick(
            "WiFi තත්ත්වය:\n%s\n(මේක server එකේ WiFi එක; ඔබේ "
            "phone එකේ WiFi එක මට බලන්න බැහැ.)" % result,
            "WiFi thathwaya:\n%s\n(Meka server eke WiFi eka; "
            "oyage phone eke WiFi eka mata balanna ba.)" % result,
            "WiFi status:\n%s\n(This is the server's WiFi; I "
            "can't see your phone's WiFi.)" % result)

    reply = _translation_reply(lang, text, lower)
    if reply:
        return reply
    reply = _personal_reply(lang, lower)
    if reply:
        return reply
    reply = _followup_reply(lang, lower)
    if reply:
        return reply
    reply = _day_work_reply(lang, lower)
    if reply:
        return reply

    # --- learning: Dulanjan teaches JARVIS ---
    match = re.match(
        r"(?:igena\s*ganna|igenaganna|learn|ඉගෙන\s*ගන්න|"
        r"meka mathaka thiyaganna|මේක මතක තියාගන්න)"
        r"\s*[:\-]?\s*(.+?)\s*=\s*(.+)$",
        text, re.IGNORECASE | re.DOTALL)
    if match:
        return _teach_reply(lang, match.group(1).strip(),
                            match.group(2).strip())

    match = re.match(
        r"(?:meka mathaka thiyaganna|මේක මතක තියාගන්න)\s*[:\-]\s*(.+)$",
        text, re.IGNORECASE | re.DOTALL)
    if match:
        memory.add_note(match.group(1))
        return pick("හරි, ඒක සටහනක් විදිහට මතක තියාගත්තා.",
                    "Hari, eka satahanak widiyata mathaka thiyagaththa.",
                    "Got it, saved as a note.")

    # Teach the last unknown question directly: "uththare: ..."
    match = re.match(
        r"(?:uththare|uththara|answer|පිළිතුර)\s*[:\-]\s*(.+)$",
        text, re.IGNORECASE | re.DOTALL)
    if match:
        question = memory.last_unknown()
        if not question:
            return pick(
                "මොන ප්‍රශ්නයටද? 'ඉගෙන ගන්න: ප්‍රශ්නය = පිළිතුර' "
                "කියලා කියන්න.",
                "Mona prashnetada? 'igena ganna: prashnaya = "
                "uththare' kiyala kiyanna.",
                "For which question? Say 'learn: question = answer'.")
        reply = _teach_reply(lang, question, match.group(1).strip())
        memory.set_last_unknown("")
        return reply

    # Fact correction: "eka waradi, mage kamathima kama burger"
    # updates the FACT, not whatever question was last unknown.
    match = re.match(
        r"(?:eka\s+)?waradi\s*[,\-]?\s*mage\s+"
        r"(kamathima (?:kama|kema|paata|bima)|gym time|"
        r"phone number|upan dinaya|wada karana thana)\s+(.+)$",
        text, re.IGNORECASE)
    if not match:
        # Existing fact key wins: "mage kamathima kama burger"
        # updates that fact, not kamathima="kama burger".
        for fact_key in sorted(memory.all_facts(), key=len,
                               reverse=True):
            match = re.match(
                r"(?:eka\s+)?waradi\s*[,\-]?\s*mage\s+"
                + re.escape(fact_key) + r"\s+(.+)$",
                text, re.IGNORECASE)
            if match:
                match = (fact_key, match.group(1))
                break
        else:
            match = None
    if match and isinstance(match, tuple):
        key, value = match
        if key.lower() == "kamathima kema":
            key = "kamathima kama"
        memory.remember(key, value)
        return pick("හරි, හදාගත්තා. ඔබේ %s %s." % (key, value),
                    "Hari, hadagaththa. Oyage %s %s." % (key, value),
                    "Fixed. Your %s is %s." % (key.lower(), value))
    if not match:
        match = re.match(
            r"(?:eka\s+)?waradi\s*[,\-]?\s*mage\s+(.+?)\s+(.+)$",
            text, re.IGNORECASE)
    if match:
        key = re.sub(r"\s+eka$", "", match.group(1).strip(),
                     flags=re.IGNORECASE)
        if key.lower() == "kamathima kema":
            key = "kamathima kama"
        value = match.group(2).strip()
        memory.remember(key, value)
        return pick("හරි, හදාගත්තා. ඔබේ %s %s." % (key, value),
                    "Hari, hadagaththa. Oyage %s %s." % (key, value),
                    "Fixed. Your %s is %s." % (key.lower(), value))
    match = re.match(
        r"mage\s+(.+?)\s+.+?\s+nemei\s*[,\-]?\s*(.+)$",
        text, re.IGNORECASE)
    if match:
        key = re.sub(r"\s+eka$", "", match.group(1).strip(),
                     flags=re.IGNORECASE)
        value = match.group(2).strip()
        memory.remember(key, value)
        if key.lower() in ("nama", "name"):
            memory.remember("name", value)
            memory.remember("nama", value)
        return pick("හරි, හදාගත්තා. ඔබේ %s %s." % (key, value),
                    "Hari, hadagaththa. Oyage %s %s." % (key, value),
                    "Fixed. Your %s is %s." % (key.lower(), value))

    # Correction of the last learned answer he heard.
    match = re.match(
        r"(?:eka\s+)?waradi\s*[,:\-]?\s*"
        r"(?:hari\s+(?:uththare|uththara|eka)\s*[:\-]?\s*)?(.+)$",
        text, re.IGNORECASE | re.DOTALL)
    if not match:
        match = re.match(
            r"වැරදියි\s*[,:\-]?\s*"
            r"(?:හරි\s+(?:පිළිතුර|එක)\s*[:\-]?\s*)?(.+)$",
            text, re.DOTALL)
    if not match:
        match = re.match(
            r"(?:that'?s\s+)?wrong\s*[,:\-]?\s*"
            r"(?:the\s+)?(?:correct\s+)?(?:answer\s+is\s*)?(.+)$",
            text, re.IGNORECASE | re.DOTALL)
    if match:
        question = memory.last_learned() or memory.last_unknown()
        if not question:
            return pick(
                "මොකක්ද වැරදි? 'ඉගෙන ගන්න: ප්‍රශ්නය = පිළිතුර' "
                "කියලා හරි එක කියන්න.",
                "Mokakda waradi? 'igena ganna: prashnaya = "
                "uththare' kiyala hari eka kiyanna.",
                "What was wrong? Say 'learn: question = answer' "
                "with the correct answer.")
        reply = _teach_reply(lang, question, match.group(1).strip())
        memory.set_last_unknown("")
        return reply

    if lower in {"igena gath dewal", "igena gaththa dewal",
                 "ugannapu dewal", "learned", "what have you learned",
                 "ඉගෙන ගත් දේවල්", "igena gath dewal balanna",
                 "ugannapu dewal balanna", "mage mathaka monawada",
                 "mage mathaka", "mathaka balanna",
                 "mathaka thiyagath dewal"}:
        return _memory_overview_reply(lang)

    match = re.match(
        r"(?:igena gath(?:tha)? eka amathaka karanna|"
        r"forget learned|ඉගෙන ගත් එක අමතක කරන්න)"
        r"\s*[:\-]?\s*(.+)$",
        text, re.IGNORECASE | re.DOTALL)
    if match:
        forgotten = memory.forget_learned(match.group(1).strip())
        if forgotten is None:
            return pick("ඒක මම ඉගෙන ගෙන හිටියේ නැහැ.",
                        "Eka mama igena gena hitiye na.",
                        "I hadn't learned that.")
        return pick("හරි, '%s' අමතක කළා." % forgotten,
                    "Hari, '%s' amathaka kala." % forgotten,
                    "Done, I forgot '%s'." % forgotten)

    # --- conversation history (permanent; survives brain swaps) ---
    if lower in {"history", "history balanna", "history eka balanna",
                 "katha history", "katha history balanna",
                 "show history", "history බලන්න", "ඉතිහාසය බලන්න",
                 "ඉතිහාසය"}:
        return _history_view_reply(lang)
    if lower in {"history makanna", "history eka makanna",
                 "clear history", "delete history",
                 "history මකන්න", "ඉතිහාසය මකන්න"}:
        count = memory.clear_history()
        return pick(
            "හරි, කතා history එක මැකුවා (%d). ඔබ උගන්නපු දේවල් සහ "
            "මතක තියාගත් දේවල් එහෙමම තියෙනවා." % count,
            "Hari, katha history eka makuwa (%d). Oya ugannapu "
            "dewal saha mathaka thiyagath dewal ehemama thiyenawa."
            % count,
            "Done, conversation history erased (%d turns). What "
            "you taught me and asked me to remember stays." % count)
    # Version / last-update: local truth, before fuzzy time/API.
    if _is_update_time_request(lower):
        return _update_time_reply(lang)
    if _is_version_request(lower):
        return _version_reply(lang)
    # Deploy proof / self-test: local, before fuzzy/API (IMG_2284).
    if _is_deploy_status_request(lower):
        return _deploy_status_reply(lang)
    if _is_self_test_request(lower):
        return _self_test_reply(lang)
    if _is_proposal_followup(lower):
        return _proposal_status_reply(lang)
    # Resume beats recall/API: "kalin karapu eka nawatha
    # patanganna" continues the last topic from permanent history.
    if _is_resume_request(lower):
        return _resume_reply(lang)
    neg = re.match(r".*?\bnemei[, ]\s*(.+)$", lower)
    if neg and re.search(r"\b(weather|dinaya|welawa)\b",
                         lower[:neg.start(1)]):
        return handle(neg.group(1))
    wage = re.match(r"kalin\b.*\bwage\s+(.+)$", lower)
    if wage and re.search(r"\b(caption|poem|sindu|kathawak|"
                          r"hadanna|liyanna)\b", wage.group(1)):
        return handle(wage.group(1))
    everyday = _everyday_reply(lang, lower)
    if everyday:
        return everyday
    # Design-service price is Dulanjan's own quote, not a shop
    # product to web-search (design price hijack).
    design_price = _design_price_reply(lang, lower)
    if design_price:
        return design_price
    price = _price_reply(lang, text, lower)
    if price:
        return price
    batch = _batch_everyday_reply(lang, lower)
    if batch:
        return batch
    # Bare "customer message": no topic for the API brain to
    # draft from, so it only asked a clarifying question. Give
    # the ready default draft locally, before API routing.
    if _is_bare_customer_message(lower):
        return _default_draft_reply(lang, lower)
    if _is_recall_request(lower) or "last conversation" in lower \
            or "what were we talking" in lower:
        return _history_recall_reply(lang)

    # --- self-update proposals: JARVIS proposes, Dulanjan approves ---
    # Normalize trailing punctuation: Dulanjan typed "Proposal 1
    # allow karanna." (2026-12-26 screenshot) and the period broke
    # the $-anchored match, so Gemini answered instead of the
    # approval actually running. Chat approve must always work.
    cmd = lower.strip().strip(".!?…").strip()
    cmd = cmd.replace("balannako", "balanna")
    cmd = cmd.replace("penwanna", "balanna")
    cmd = re.sub(r"^mage\s+(documents|actions|proposals|"
                 r"satahan)(\s+monawada)?$", r"\1 balanna", cmd)
    cmd = cmd.replace("allow කරන්න", "allow karanna")
    if cmd in {"proposals", "proposals balanna",
               "proposal balanna", "proposals බලන්න",
               "show proposals", "pending proposals"}:
        return _proposals_list_reply(lang)
    match = re.match(
        r"proposal\s+#?(\d+)(?:\s+eka)?\s+(?:allow karanna|"
        r"allow|approve|approve karanna|hari|ow|අනුමත කරන්න)$",
        cmd)
    if match:
        return proposals.approve_proposal(int(match.group(1)), lang)
    match = re.match(
        r"proposal\s+#?(\d+)(?:\s+eka)?\s+(?:epa|reject|"
        r"reject karanna|cancel karanna|එපා)$", cmd)
    if match:
        return proposals.reject_proposal(int(match.group(1)), lang)
    match = re.match(
        r"proposal\s+#?(\d+)(?:\s+eka)?\s*(?:balanna|බලන්න)?$",
        cmd)
    if match:
        proposal = proposals.get_proposal(int(match.group(1)))
        if proposal is None:
            return pick("ඒ අංකයේ proposal එකක් නැහැ.",
                        "E ankaye proposal ekak na.",
                        "There is no proposal with that number.")
        return proposals.summary_text(proposal, lang)
    match = re.match(
        r"(?:proposal ekak hadanna|proposal hadanna|"
        r"make a proposal|proposal එකක් හදන්න)"
        r"\s*[:\-]?\s*(.+)$", text, re.IGNORECASE | re.DOTALL)
    if match:
        return _feature_request_reply(lang, match.group(1).strip())

    # --- Kali agent jobs: approval card first, agent runs later ---
    if cmd in {"kali", "kali jobs", "kali jobs balanna",
               "kali status", "kali agent", "kali jobs බලන්න",
               "show kali jobs", "kali status eka kohomada",
               "kali agent online da", "kali online da"}:
        return kali.status_text(lang)
    match = re.match(
        r"kali job\s+#?(\d+)(?:\s+eka)?\s+(?:allow karanna|"
        r"allow|approve|approve karanna|hari|ow)$", cmd)
    if match:
        return kali.approve_job(int(match.group(1)), lang)
    match = re.match(
        r"kali job\s+#?(\d+)(?:\s+eka)?\s+(?:epa|reject|"
        r"reject karanna|cancel karanna)$", cmd)
    if match:
        return kali.reject_job(int(match.group(1)), lang)


    # --- Stage 2 documents: list/read saved files ---
    if cmd in {"documents", "documents balanna", "document balanna",
               "documents බලන්න", "show documents", "files balanna"}:
        return documents.list_text(lang)
    match = re.match(
        r"document\s+#?(\d+)(?:\s+eka)?\s*(?:balanna|බලන්න)?$",
        cmd)
    if match:
        doc = documents.get_document(int(match.group(1)))
        if doc is None:
            return pick("ඒ අංකයේ document එකක් නැහැ.",
                        "E ankaye document ekak na.",
                        "There is no document with that number.")
        return documents.read_text(doc, lang)

    # --- Stage 3 actions: draft, Dulanjan approves, copy-ready ---
    # JARVIS has no Facebook/email login: approve NEVER publishes.
    if cmd in {"actions", "actions balanna", "action balanna",
               "actions බලන්න", "show actions", "drafts balanna"}:
        return actions.list_text(lang)
    match = re.match(
        r"action\s+#?(\d+)(?:\s+eka)?\s+(?:allow karanna|"
        r"allow|approve|approve karanna|hari|ow)$", cmd)
    if match:
        return actions.approve_action(int(match.group(1)), lang)
    match = re.match(
        r"action\s+#?(\d+)(?:\s+eka)?\s+(?:epa|reject|"
        r"reject karanna|cancel karanna)$", cmd)
    if match:
        return actions.reject_action(int(match.group(1)), lang)
    match = re.match(
        r"action\s+#?(\d+)(?:\s+eka)?\s*(?:balanna|බලන්න)?$",
        cmd)
    if match:
        action = actions.get_action(int(match.group(1)))
        if action is None:
            return pick("ඒ අංකයේ action එකක් නැහැ.",
                        "E ankaye action ekak na.",
                        "There is no action with that number.")
        return actions.read_text(action, lang)

    # Kali ping asked in chat: create a PENDING job (approval
    # card first, agent runs it later) even with no API brain.
    kali_tool = None
    kali_target = ""
    match = re.match(
        r"(?:kali eken\s+)?([a-z0-9][a-z0-9.\-]*\.[a-z]{2,}|"
        r"\d{1,3}(?:\.\d{1,3}){3})\s+ping karanna$", cmd)
    if match:
        kali_tool, kali_target = "ping", match.group(1)
    if not kali_tool:
        match = re.match(
            r"(?:kali eken\s+)?([a-z0-9][a-z0-9.\-]*\.[a-z]{2,})"
            r"\s+(?:dns(?:\s+lookup)?\s+(?:balanna|karanna)|"
            r"dns balanna)$", cmd)
        if match:
            kali_tool, kali_target = "dns_lookup", match.group(1)
    if not kali_tool and cmd in (
            "kali eken system_info karanna", "kali system_info",
            "kali system info balanna"):
        kali_tool = "system_info"
    match = kali_tool
    if match:
        try:
            job = kali.create_job(kali_tool, kali_target,
                                  request=text)
        except kali.KaliError as exc:
            return str(exc)
        return pick(
            "Kali job #%d හැදුවා: %s %s. Approval card එක approve "
            "කළාම, Kali agent එක online නම් run වෙනවා."
            % (job["id"], kali_tool, kali_target),
            "Kali job #%d haduwa: %s %s. Approval card eka "
            "approve kalama, Kali agent eka online nam run wenawa."
            % (job["id"], kali_tool, kali_target),
            "Created Kali job #%d: %s %s. Approve the card and "
            "it runs when the Kali agent is online."
            % (job["id"], kali_tool, kali_target))
    if "wifi" in lower and any(
            w in lower for w in ("balanna", "status", "kohomada",
                                 "check")):
        result = wifi.status()
        return pick(
            "WiFi තත්ත්වය:\n%s\n(මේක server එකේ WiFi එක; ඔබේ "
            "phone එකේ WiFi එක මට බලන්න බැහැ.)" % result,
            "WiFi thathwaya:\n%s\n(Meka server eke WiFi eka; "
            "oyage phone eke WiFi eka mata balanna ba.)" % result,
            "WiFi status:\n%s\n(This is the server's WiFi; I "
            "can't see your phone's WiFi.)" % result)

    # --- learned answers: what Dulanjan taught beats guessing ---
    learned = memory.find_learned(text)
    if learned:
        memory.set_last_learned(learned.get("q", ""))
        return learned.get("a", "")

    # --- self-location: "Dan oya inna rata mokakda?" ---
    # Honest answer, not a search: JARVIS runs on a cloud server,
    # with its clock set to Dulanjan's place (Dubai by default).
    if any(p in lower for p in (
            "oya inna rata", "oya inne kohe", "oya kohe innawada",
            "oya koheda inne", "oyage rata", "dan oya inne",
            "where are you", "which country are you",
            "ඔයා ඉන්න රට", "ඔබ ඉන්න රට", "ඔයා ඉන්නේ කොහෙද",
            "ඔබ ඉන්නේ කොහෙද", "ඔයාගේ රට")):
        return pick(
            "මම cloud server එකක ඉන්නේ, රටක් කියලා එකක් නැහැ. "
            "මගේ වෙලාව %s වලට හදලා තියෙන්නේ ඔබ ඉන්නේ එහේ නිසා."
            % clock.place(lang),
            "Mama cloud server ekaka inne, ratak kiyala ekak na. "
            "Mage welawa %s walata hadala thiyenne oya inne ehe nisa."
            % clock.place(lang),
            "I run on a cloud server, so I don't have a country. "
            "My clock is set to %s because that's where you are."
            % clock.place(lang))

    # --- remember / recall (English, Singlish, Sinhala) ---
    match = re.match(r"remember (?:my )?(.+?) is (.+)", text, re.IGNORECASE)
    if not match:
        # Reversed order (live 2026-12-26): "mathaka thiyanna
        # mage kamathima kama kottu" - this used to fall through
        # to the API brain tool, which stored a non-canonical
        # key local recall could not find.
        match = re.match(
            r"(?:meka\s+)?mathaka thiya(?:nna|ganna)[:\s]+mage "
            r"(kamathima (?:kama|kema|paata|bima)|gym time|"
            r"phone number|upan dinaya|wada karana thana) (.+)$",
            text, re.IGNORECASE)
    if not match:
        match = re.match(
            r"(?:meka\s+)?mathaka thiya(?:nna|ganna)[:\s]+mage "
            r"(.+?) eka (.+)$", text, re.IGNORECASE)
    if not match:
        # "mage gym time eka heta 6ta mathaka thiyanna": the key
        # ends at "eka", the value is what follows it.
        match = re.match(r"mage (.+?) eka (.+?) mathaka thiyanna$",
                         text, re.IGNORECASE)
    if not match:
        match = re.match(
            r"mage (.+? thana) (.+?) mathaka thiyanna$",
            text, re.IGNORECASE)
    if not match:
        # Known multi-word keys: "mage kamathima kama pizza ..."
        # is key "kamathima kama", value "pizza" - the generic
        # one-word parse saved kamathima="kama pizza".
        match = re.match(
            r"mage (kamathima (?:kama|kema|paata|bima)|gym time|"
            r"phone number|upan dinaya|wada karana thana) "
            r"(.+?) mathaka thiyanna$", text, re.IGNORECASE)
    if not match:
        match = re.match(r"mage (.+?) (.+?) mathaka thiyanna$", text,
                         re.IGNORECASE)
    if not match:
        match = re.match(r"මගේ (.+?) (.+?) මතක තියන්න$", text)
    if match:
        key, value = match.group(1).strip(), match.group(2).strip()
        if key.lower() == "kamathima kema":
            key = "kamathima kama"
        memory.remember(key, value)
        return pick(
            "හරි. ඔබේ %s %s කියලා මම මතක තියාගත්තා." % (key, value),
            "Hari. Oyage %s %s kiyala mama mathaka thiyagaththa."
            % (key, value),
            "Got it. I'll remember your %s is %s." % (key.lower(), value))

    # "mage <fact> kawadda/kiyada/mokakda?" is fact recall, NOT
    # the date/time intent - it must win over the fuzzy "kawadda"
    # date match below (live bug 2026-12-26: gym time -> date).
    text = text.replace("නම", "nama")
    match = re.match(
        r"(?:what is|when is|what time is) my (.+?)\??$",
        text, re.IGNORECASE)
    if not match:
        match = re.match(
            r"mage (.+?) (?:mokakda|mokadda|kawadda|kawada|"
            r"kiyada|keeyada|monawada|monada)\??$",
            text, re.IGNORECASE)
    if not match:
        # Bare known fact, no "mage": "kamathima kama mokakda"
        match = re.match(
            r"(kamathima (?:kama|kema|paata)(?: eka)?) "
            r"(?:mokakda|mokadda|monawada|monada)\??$",
            text, re.IGNORECASE)
    if not match:
        match = re.match(
            r"මගේ (.+?) (?:මොකක්ද|කවද්ද|කීයද)\??$", text)
    if match and match.group(1).strip().lower() in {
            "satahan", "notes", "reminders", "documents",
            "actions", "proposals", "facts"}:
        match = None  # list question, handled below
    if match:
        key, value = _fact_lookup(match.group(1))
        if value is None:
            memory.set_last_unknown(text)
            return pick(
                "ඔබේ %s මම තාම දන්නේ නැහැ. මට උගන්නන්න: "
                "'පිළිතුර: <පිළිතුර>'." % key,
                "Oyage %s mama thama danne na. Mata ugannanna: "
                "'uththare: <uththare>'." % key,
                "I don't know your %s yet. Teach me: "
                "'answer: <answer>'." % key.lower())
        return pick("ඔබේ %s %s." % (key, value),
                    "Oyage %s %s." % (key, value),
                    "Your %s is %s." % (key.lower(), value))

    match = re.match(r"(?:forget|amathaka karanna) (?:my |mage )?(.+)$",
                     text, re.IGNORECASE)
    if not match:
        match = re.match(r"(?:mage )?(.+?) amathaka karanna$",
                         text, re.IGNORECASE)
    if match:
        key = re.sub(r"\s+(?:eka|එක)$", "",
                     match.group(1).strip(), flags=re.IGNORECASE)
        forgotten = memory.forget(key)
        if key.lower() in ("name", "nama"):
            # Forget both spellings, or the alias recall would
            # resurrect the name he just asked to forget.
            forgotten = memory.forget(
                "nama" if key.lower() == "name" else "name") \
                or forgotten
        if forgotten:
            return pick("හරි, %s අමතක කළා." % key,
                        "Hari, %s amathaka kala." % key,
                        "Done, I forgot your %s." % key.lower())
        return pick("ඒක මම මතක තියාගෙන හිටියේ නැහැ.",
                    "Eka mama mathaka thiyagena hitiye na.",
                    "I wasn't remembering that.")

    if lower in {"facts", "mathaka", "මතක", "facts balanna",
                 "mathaka balanna", "mage mathaka",
                 "mage mathaka monawada", "mathaka thiyagath dewal",
                 "mathaka thiyagaththa dewal"}:
        return _memory_overview_reply(lang)

    # --- notes ---
    match = re.match(r"(?:note|satahana|සටහන)\s*[:\-]?\s+(.+)$", text,
                     re.IGNORECASE | re.DOTALL)
    if match:
        memory.add_note(match.group(1))
        return pick("සටහන දැම්මා.", "Satahana damma.", "Note saved.")
    if lower in {"notes", "satahan", "සටහන්", "satahan balanna",
                 "satahan penwanna", "mage satahan monawada",
                 "mage satahan"}:
        notes = memory.all_notes()
        if not notes:
            return pick("සටහන් මුකුත් නැහැ.", "Satahan mukuth na.",
                        "No notes saved yet.")
        return "\n".join("%d. %s" % (i, n) for i, n in enumerate(notes, 1))

    # --- reminders ---
    if lower.strip(".!? ") in {
            "mata reminder ekak danna", "reminder ekak danna",
            "reminder ekak hadanna", "mata reminder ekak hadanna",
            "mathak karanna", "mata mathak karanna",
            "mathak karannako", "mata mathak karannako",
            "remind me", "add a reminder", "set a reminder",
            "මතක් කරන්න", "reminder එකක් දාන්න"}:
        return _reminder_ask_reply(lang)
    match = re.match(
        r"(?:mata\s+)?(heta|ada|tomorrow|today)\s+"
        r"(?:mathak karanna|reminder ekak danna|remind me)$",
        lower)
    if match:
        return _reminder_ask_reply(lang, match.group(1))
    match = re.match(
        r"(?:remind me(?: to)?|mathak karanna|mathak karannako|"
        r"mata mathak karannako|mata mathak karanna|මතක් කරන්න)"
        r"\s*[:\-]?\s+(.+)$",
        text, re.IGNORECASE | re.DOTALL)
    if match:
        subject = match.group(1).strip()
        if subject.lower().strip(".!? ") in _REMINDER_TIME_ONLY:
            return _reminder_ask_reply(lang, subject)
        memory.add_reminder(subject)
        return pick("හරි, reminder එක දැම්මා. 'reminders' කියලා බලන්න.",
                    "Hari, reminder eka damma. 'reminders' kiyala balanna.",
                    "Reminder saved. Type 'reminders' to see them.")
    if lower in {"reminders", "reminder balanna", "reminders balanna"}:
        items = memory.all_reminders()
        if not items:
            return pick("Reminders මුකුත් නැහැ.", "Reminders mukuth na.",
                        "No reminders saved.")
        return "\n".join(
            "%d. %s" % (i, item.get("text", ""))
            for i, item in enumerate(items, 1))
    match = re.match(r"reminder\s+(\d+)\s+(?:done|iwarai|ඉවරයි)$",
                     lower)
    if match:
        done = memory.complete_reminder(int(match.group(1)))
        if done is None:
            return pick("ඒ අංකයේ reminder එකක් නැහැ.",
                        "E ankaye reminder ekak na.",
                        "There is no reminder with that number.")
        return pick("හරි, ඉවර කළා: %s" % done,
                    "Hari, iwara kala: %s" % done,
                    "Done: %s" % done)

    # --- system ---
    if lower in {"diagnose", "selftest", "health", "diagnose karanna"}:
        lines = health.diagnose()
        online = is_online()
        lines.append("Internet: %s" % (
            "online" if online else "offline (core still works)"))
        return pick("මගේ check එක:\n", "Mage check eka:\n",
                    "Self-check:\n") + "\n".join("- " + l for l in lines)

    if lower in {"status", "thathwaya"}:
        # Bare "status" is Dulanjan's Singlish shorthand, not an
        # English sentence - mirror Singlish (interface test
        # 2026-12-26 got the English reply). A full English
        # question ("what is your status") still gets English
        # via the fuzzy branch below.
        lang = language.SINGLISH
        if is_online():
            return pick("Online. ප්‍රධාන commands වැඩ කරනවා; weather/search/AI උත්තර වලට internet ඕනේ, ඒවා සමහර වෙලාවට fail වෙන්න පුළුවන්.",
                        "Online. Pradhana commands wada karanawa; weather/search/AI uththara walata internet one, ewa samahara welawata fail wenna puluwan.",
                        "Online. Core commands work; weather/search/AI replies need internet and can sometimes fail.")
        return pick(
            "Offline. ඒත් මතකය/සටහන්/reminders වගේ ප්‍රධාන වැඩ වැඩ කරනවා; web "
            "commands වලට විතරක් internet ඕනේ.",
            "Offline. Eth mathakaya/satahan/reminders wage pradhana wada wada karanawa; "
            "web commands walata witharak internet one.",
            "Offline. Core commands, memory and notes still work; "
            "web commands need internet.")

    if lower in {"model", "model eka", "ai model"}:
        return pick("AI model එක: ", "AI model eka: ",
                    "AI model: ") + model.status()

    if lower in {"privacy", "pudgalika", "පෞද්ගලිකත්වය"}:
        return _privacy_reply(lang)

    if lower.startswith("open "):
        site = lower[5:].strip()
        url = SITES.get(site)
        if url is None:
            return pick("'%s' open කරන්න මම දන්නේ නැහැ. මේවා පුළුවන්: %s"
                        % (site, ", ".join(SITES)),
                        "'%s' open karanna mama danne na. Mewa puluwan: %s"
                        % (site, ", ".join(SITES)),
                        "I don't know how to open '%s' yet. Try: %s"
                        % (site, ", ".join(SITES)))
        if not is_online():
            return pick("දැන් offline නිසා websites open කරන්න බැහැ.",
                        "Dan offline nisa websites open karanna ba.",
                        "You're offline, so I can't open websites now.")
        webbrowser.open(url)
        return pick("%s open කරනවා..." % site, "%s open karanawa..." % site,
                    "Opening %s..." % site)

    # --- who is the president/PM: search, never guess ---
    # "Sri Lanka janadhipathi kawda" must name the current
    # holder from a source, not the brain's memory.
    if re.search(r"\b(janadhipathi|janadhipathiya|agamathi|"
                 r"president|prime minister)\b|ජනාධිපති|අගමැති",
                 lower) and re.search(
                     r"\b(kawda|kawuda|who)\b|කවුද", lower):
        found = _search_reply(lang, text)
        if found:
            return found
        # Search found nothing: fall through to the brain /
        # teach fallback instead of inventing a name.

    # --- explicit internet search (learned answers already won) ---
    match = re.match(
        r"(?:hoyanna|internet eken hoyanna|internet eke hoyanna|search|හොයන්න|"
        r"internet එකෙන් හොයන්න)\s*[:\-]?\s+(.+)$",
        text, re.IGNORECASE | re.DOTALL)
    if match:
        query = match.group(1).strip()
        if not search.enabled():
            return pick(
                "Internet search එක off කරලා තියෙන්නේ "
                "(JARVIS_SEARCH=off).",
                "Internet search eka off karala thiyenne "
                "(JARVIS_SEARCH=off).",
                "Internet search is turned off (JARVIS_SEARCH=off).")
        found = _search_reply(lang, query)
        if found:
            return found
        memory.set_last_unknown(query)
        return pick(
            "'%s' ගැන internet එකෙන් හොයාගන්න බැරි වුණා. "
            "ඔබ දන්නවා නම් මට උගන්නන්න: 'පිළිතුර: <පිළිතුර>'."
            % query,
            "'%s' gana internet eken hoyaganna bari una. "
            "Oya dannawa nam mata ugannanna: 'uththare: <uththare>'."
            % query,
            "I couldn't find '%s' on the internet. If you know, "
            "teach me: 'answer: <answer>'." % query)

    match = re.match(
        r"(.+?)\s+(?:gana\s+)?(?:hoyanna|search karanna|"
        r"hoyala balanna)$", text, re.IGNORECASE | re.DOTALL)
    # "mata job ekak hoyanna" is asking for job-search help, not
    # a web search for "mata job ekak" - conversation routing
    # (API brain, then local career/visa help) handles it.
    if match and match.group(1).strip().lower() not in {
            "mata", "eka", "meka"} and not _career_visa_topic(lower):
        query = match.group(1).strip()
        if not search.enabled():
            return pick(
                "Internet search එක off කරලා තියෙන්නේ "
                "(JARVIS_SEARCH=off).",
                "Internet search eka off karala thiyenne "
                "(JARVIS_SEARCH=off).",
                "Internet search is turned off (JARVIS_SEARCH=off).")
        found = _search_reply(lang, query)
        if found:
            return found
        memory.set_last_unknown(query)
        return pick(
            "'%s' ගැන internet එකෙන් හොයාගන්න බැරි වුණා." % query,
            "'%s' gana internet eken hoyaganna bari una." % query,
            "I couldn't find '%s' on the internet." % query)

    # --- live weather: own keyless source, not generic search ---
    # Generic search has no live weather, so "Dubai wala ada
    # weather eka kohomada?" used to end in "hoyaganna bari una".
    city = _weather_city(text, lower)
    if city:
        return _weather_reply(
            lang, city,
            tomorrow=any(w in lower for w in ("heta", "tomorrow",
                                               "හෙට")))

    # --- fuzzy intents: word order / extra words still match ---
    words = set(re.findall(r"[a-z']+", lower))
    # Which place/country is that time? ("E kohe welawada?",
    # "E mona rate welawada?") - answer the place, not just repeat.
    if ("welawa" in lower or "වෙලාව" in lower) and any(
            w in lower for w in ("kohe", "mona rate", "mona rataka",
                                 "kawada rate", "කොහේ", "මොන රටේ",
                                 "මොන රටක")):
        return _place_time_reply(lang)
    if "time" in words and any(
            w in words for w in ("country", "place", "timezone",
                                 "zone")):
        return _place_time_reply(lang)
    if "welawa" in lower or "welava" in lower or \
            "වෙලාව" in lower or "time" in words and any(
            w in words for w in ("what", "tell", "please")):
        return _time_reply(lang)
    if ("heta" in lower or "tomorrow" in words) and "nemei" not in lower and any(
            w in lower for w in ("dinaya", "date", "dawasa",
                                 "දිනය")):
        return _date_reply(lang, offset_days=1)
    if "dinaya" in lower or "දිනය" in lower or "kawadda" in lower or \
            "mona dawasada" in lower or "date" in words or (
            "day" in words and "today" in words):
        return _date_reply(lang)
    if "reminder" in lower and any(
            w in lower for w in ("balanna", "penwanna", "show", "list",
                                 "බලන්න")):
        items = memory.all_reminders()
        if not items:
            return pick("Reminders මුකුත් නැහැ.", "Reminders mukuth na.",
                        "No reminders saved.")
        return "\n".join(
            "%d. %s" % (i, item.get("text", ""))
            for i, item in enumerate(items, 1))
    if ("satahan" in lower or "සටහන්" in lower or "notes" in words) \
            and any(w in lower for w in ("balanna", "penwanna", "show",
                                         "බලන්න")):
        notes = memory.all_notes()
        if not notes:
            return pick("සටහන් මුකුත් නැහැ.", "Satahan mukuth na.",
                        "No notes saved yet.")
        return "\n".join("%d. %s" % (i, n) for i, n in enumerate(notes, 1))
    if "diagnose" in lower or "selftest" in lower:
        lines = health.diagnose()
        lines.append("Internet: %s" % (
            "online" if is_online() else "offline (core still works)"))
        return pick("මගේ check එක:\n", "Mage check eka:\n",
                    "Self-check:\n") + "\n".join("- " + l for l in lines)
    if "privacy" in lower or "පෞද්ගලික" in lower:
        return _privacy_reply(lang)
    if "model" in words and any(
            w in lower for w in ("mokakda", "mokadda", "what", "which",
                                 "balanna", "wisthara")):
        return pick("AI model එක: ", "AI model eka: ",
                    "AI model: ") + model.status()
    if "status" in words and any(
            w in lower for w in ("mokakda", "what", "balanna", "check",
                                 "kohomada", "eka")):
        if is_online():
            return pick("Online. ප්‍රධාන commands වැඩ කරනවා; weather/search/AI උත්තර වලට internet ඕනේ, ඒවා සමහර වෙලාවට fail වෙන්න පුළුවන්.",
                        "Online. Pradhana commands wada karanawa; weather/search/AI uththara walata internet one, ewa samahara welawata fail wenna puluwan.",
                        "Online. Core commands work; weather/search/AI replies need internet and can sometimes fail.")
        return pick(
            "Offline. ඒත් මතකය/සටහන්/reminders වගේ ප්‍රධාන වැඩ වැඩ කරනවා.",
            "Offline. Eth mathakaya/satahan/reminders wage pradhana wada wada karanawa.",
            "Offline. Core commands still work.")
    if ("udaw" in lower or "උදව්" in lower) and "puluwanda" not in lower \
            and "පුළුවන්ද" not in lower and len(words) <= 5:
        return HELP[lang]

    # --- feature/tool request: proposal + Dulanjan's approval ---
    # Never applied directly. The API brain writes a proposal card;
    # Dulanjan reviews and approves/rejects (page buttons or chat).
    if _is_feature_request(lower):
        return _feature_request_reply(lang, text)

    # --- conversation routing ---
    # Order: known commands + taught answers (above) always win,
    # then rule-brain small talk, then the free API brain when
    # configured (normal conversation, with permanent history as
    # context), then internet search, then teach fallback. With no
    # API configured this is exactly the old behaviour.
    answer = brain.reply(text, lang)
    if answer:
        return answer
    note = ""
    if model.api_configured():
        reply, note = model.try_generate(text, lang)
        if reply:
            return reply
        # API down / limit hit: fall through to search + fallback,
        # keeping the honest note for the final reply.
    elif model.current_name() != "rule":
        # Local model (RWKV/GPT4All) or API selected without a key:
        # search first for questions, then the model (which explains
        # clearly if it cannot run), as before.
        if _looks_like_question(text):
            found = _search_reply(lang, text)
            if found:
                return found
        return model.generate(text, lang)
    # Unknown question: try the internet before asking to be
    # taught - but personal questions ("mage phone eka koheda")
    # are not web-searchable; teach fallback instead.
    if _looks_like_question(text) and not re.match(
            r"(mage|my|mata|heta mata)\b", lower) \
            and not _career_visa_topic(lower) \
            and not _default_draft_topic(lower):
        found = _search_reply(lang, text)
        if found:
            return found
    # Job/interview/visa help, locally, when the API brain is
    # down - never the teach fallback for these ordinary asks.
    career = _career_visa_reply(lang, lower)
    if career:
        return career
    # Bare customer/YouTube/Facebook/TikTok draft ask: a ready
    # default draft on an approval card, never teach fallback.
    # No API-error note - the draft WAS created.
    draft = _default_draft_reply(lang, lower)
    if draft:
        return draft
    # Unknown: remember it so "uththare: ..." can teach it.
    if "caption" in lower:
        ask = pick(
            "Caption එකක් හදන්න පුළුවන්. මොනවා ගැනද, "
            "කාටද කියලා කියන්න, මම හදලා දෙන්නම්.",
            "Caption ekak hadanna puluwan. Monawa ganada, "
            "katada kiyala kiyanna, mama hadala dennam.",
            "I can write a caption. Tell me what it's "
            "about and who it's for.")
        return (note + "\n" + ask) if note else ask
    memory.set_last_unknown(text)
    fallback = brain.fallback(text, lang)
    return (note + "\n" + fallback) if note else fallback
