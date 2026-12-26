"""Command handling for JARVIS - Sinhala, Singlish and English.

Language lock: the reply language mirrors the user's language
(core/language.py). Commands work in all three, e.g. time / welawa /
වෙලාව. Everything here works offline except open/search.
"""

import re
import socket
import webbrowser
from datetime import datetime

from core import brain, health, language, memory, model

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
  සටහන <text>             - සටහනක් දාන්න
  සටහන්                    - සටහන් බලන්න
  මතක් කරන්න <text>       - reminder එකක් දාන්න
  reminders                - reminders බලන්න
  reminder <අංකය> ඉවරයි   - reminder එක ඉවර කරන්න
  status                   - internet තියෙනවද බලන්න
  diagnose                 - මගේ health check එක
  model                    - AI model එකේ විස්තර
  privacy                  - ඔබේ දේවල් ආරක්ෂා වෙන විදිහ
  exit                     - නවත්තන්න
ඉතිරි සියල්ල internet නැතුවත් වැඩ කරනවා.""",
    language.SINGLISH: """Mata karanna puluwan dewal:
  udaw                     - me list eka
  welawa                   - dan welawa
  dinaya                   - ada dinaya
  mage <deya> <agaya> mathaka thiyanna - deyak mathaka thiyaganna
  mage <deya> mokakda      - mathaka thiyagath deya ahanna
  mathaka                  - mathaka thiyagath siyalla
  satahana <text>          - satahanak danna
  satahan                  - satahan balanna
  mathak karanna <text>    - reminder ekak danna
  reminders                - reminders balanna
  reminder <ankaya> iwarai - reminder eka iwara karanna
  status                   - internet thiyenawada balanna
  diagnose                 - mage health check eka
  model                    - AI model eke wisthara
  privacy                  - oyage dewal araksha wena widiya
  exit                     - nawaththanna
Ithiri siyalla internet nathuwath wada karanawa.""",
    language.ENGLISH: """Commands:
  help                     - show this help
  time                     - current time
  date                     - today's date
  remember my <key> is <value>  - save a fact
  what is my <key>         - recall a saved fact
  facts                    - show everything I remember
  note <text>              - save a note
  notes                    - show saved notes
  remind me <text>         - add a reminder
  reminders                - show reminders
  reminder <number> done   - finish a reminder
  open <site>              - open google / youtube / github (internet)
  search <words>           - search the web (internet)
  status                   - check if internet is available
  diagnose                 - self-check and safe auto-repair
  model                    - which AI model is plugged in
  privacy                  - how your data is protected
  exit                     - quit
Everything else works fully offline.""",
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
    now = datetime.now()
    shown = now.strftime("%I:%M %p").lstrip("0")
    return language.pick(
        lang, "දැන් වෙලාව %s." % shown, "Dan welawa %s." % shown,
        "The time is %s." % shown)


def _date_reply(lang):
    now = datetime.now()
    if lang == language.SINHALA:
        return "අද %s, %s." % (_DAYS_SI[now.weekday()],
                               now.strftime("%Y-%m-%d"))
    if lang == language.SINGLISH:
        return "Ada %s, %s." % (_DAYS_SINGLISH[now.weekday()],
                                now.strftime("%Y-%m-%d"))
    return "Today is " + now.strftime("%A, %d %B %Y") + "."


def handle(command):
    """Run one command and return JARVIS's reply. Returns 'EXIT' to quit."""
    text = (command or "").strip()
    lower = text.lower()
    lang = language.detect(text)
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731

    if not text:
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

    # --- remember / recall (English, Singlish, Sinhala) ---
    match = re.match(r"remember (?:my )?(.+?) is (.+)", text, re.IGNORECASE)
    if not match:
        match = re.match(r"mage (.+?) (.+?) mathaka thiyanna$", text,
                         re.IGNORECASE)
    if not match:
        match = re.match(r"මගේ (.+?) (.+?) මතක තියන්න$", text)
    if match:
        key, value = match.group(1).strip(), match.group(2).strip()
        memory.remember(key, value)
        return pick(
            "හරි. ඔබේ %s %s කියලා මම මතක තියාගත්තා." % (key, value),
            "Hari. Oyage %s %s kiyala mama mathaka thiyagaththa."
            % (key, value),
            "Got it. I'll remember your %s is %s." % (key.lower(), value))

    match = re.match(r"what is my (.+?)\??$", text, re.IGNORECASE)
    if not match:
        match = re.match(r"mage (.+?) (?:mokakda|mokadda)\??$", text,
                         re.IGNORECASE)
    if not match:
        match = re.match(r"මගේ (.+?) මොකක්ද\??$", text)
    if match:
        key = match.group(1).strip()
        value = memory.recall(key)
        if value is None:
            return pick(
                "ඔබේ %s මම තාම දන්නේ නැහැ." % key,
                "Oyage %s mama thama danne na." % key,
                "I don't know your %s yet." % key.lower())
        return pick("ඔබේ %s %s." % (key, value),
                    "Oyage %s %s." % (key, value),
                    "Your %s is %s." % (key.lower(), value))

    match = re.match(r"(?:forget|amathaka karanna) (?:my |mage )?(.+)$",
                     text, re.IGNORECASE)
    if match:
        key = match.group(1).strip()
        if memory.forget(key):
            return pick("හරි, %s අමතක කළා." % key,
                        "Hari, %s amathaka kala." % key,
                        "Done, I forgot your %s." % key.lower())
        return pick("ඒක මම මතක තියාගෙන හිටියේ නැහැ.",
                    "Eka mama mathaka thiyagena hitiye na.",
                    "I wasn't remembering that.")

    if lower in {"facts", "mathaka", "මතක"}:
        facts = memory.all_facts()
        if not facts:
            return pick("මම තාම මුකුත් මතක තියාගෙන නැහැ.",
                        "Mama thama mukuth mathaka thiyagena na.",
                        "I don't remember anything yet.")
        return "\n".join("- %s: %s" % item for item in facts.items())

    # --- notes ---
    match = re.match(r"(?:note|satahana|සටහන)\s+(.+)$", text,
                     re.IGNORECASE | re.DOTALL)
    if match:
        memory.add_note(match.group(1))
        return pick("සටහන දැම්මා.", "Satahana damma.", "Note saved.")
    if lower in {"notes", "satahan", "සටහන්"}:
        notes = memory.all_notes()
        if not notes:
            return pick("සටහන් මුකුත් නැහැ.", "Satahan mukuth na.",
                        "No notes saved yet.")
        return "\n".join("%d. %s" % (i, n) for i, n in enumerate(notes, 1))

    # --- reminders ---
    match = re.match(
        r"(?:remind me(?: to)?|mathak karanna|මතක් කරන්න)\s+(.+)$",
        text, re.IGNORECASE | re.DOTALL)
    if match:
        memory.add_reminder(match.group(1))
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
        if is_online():
            return pick("Online. සියලුම commands වැඩ කරනවා.",
                        "Online. Siyaluma commands wada karanawa.",
                        "Online. All commands are available.")
        return pick(
            "Offline. ඒත් මගේ ප්‍රධාන වැඩ සියල්ල වැඩ කරනවා; web "
            "commands වලට විතරක් internet ඕනේ.",
            "Offline. Eth mage pradhana wada siyalla wada karanawa; "
            "web commands walata witharak internet one.",
            "Offline. Core commands, memory and notes still work; "
            "web commands need internet.")

    if lower in {"model", "model eka", "ai model"}:
        return pick("AI model එක: ", "AI model eka: ",
                    "AI model: ") + model.status()

    if lower in {"privacy", "pudgalika", "පෞද්ගලිකත්වය"}:
        return pick(
            "ඔබේ දේවල් ඔබේම device එකේ විතරයි තියෙන්නේ. මම "
            "telemetry යවන්නේ නැහැ, social media හොයන්නේ නැහැ, "
            "camera එකෙන් මුහුණු ගන්නේ නැහැ. ඔබ කියන දේ විතරයි "
            "මම මතක තියාගන්නේ.",
            "Oyage dewal oyagema device eke witharai thiyenne. Mama "
            "telemetry yawanne na, social media hoyanne na, camera "
            "eken muhunu ganne na. Oya kiyana de witharai mama "
            "mathaka thiyaganne.",
            "Your data stays on your own device. No telemetry, no "
            "social-media searching, no face capture. I only "
            "remember what you tell me to remember.")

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

    if lower.startswith("search "):
        query = text[7:].strip()
        if not is_online():
            return pick("දැන් offline නිසා web search කරන්න බැහැ.",
                        "Dan offline nisa web search karanna ba.",
                        "You're offline, so I can't search the web now.")
        webbrowser.open(
            "https://www.google.com/search?q=" + query.replace(" ", "+"))
        return pick("'%s' හොයනවා..." % query, "'%s' hoyanawa..." % query,
                    "Searching for '%s'..." % query)

    # --- fuzzy intents: word order / extra words still match ---
    words = set(re.findall(r"[a-z']+", lower))
    if "welawa" in lower or "වෙලාව" in lower or (
            "time" in words and "what" in words):
        return _time_reply(lang)
    if "dinaya" in lower or "දිනය" in lower or "kawadda" in lower or (
            "date" in words and ("what" in words or "today" in words)):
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
        return pick(
            "ඔබේ දේවල් ඔබේම device එකේ විතරයි තියෙන්නේ. මම "
            "telemetry යවන්නේ නැහැ, social media හොයන්නේ නැහැ, "
            "camera එකෙන් මුහුණු ගන්නේ නැහැ. ඔබ කියන දේ විතරයි "
            "මම මතක තියාගන්නේ.",
            "Oyage dewal oyagema device eke witharai thiyenne. Mama "
            "telemetry yawanne na, social media hoyanne na, camera "
            "eken muhunu ganne na. Oya kiyana de witharai mama "
            "mathaka thiyaganne.",
            "Your data stays on your own device. No telemetry, no "
            "social-media searching, no face capture. I only "
            "remember what you tell me to remember.")
    if "model" in words and any(
            w in lower for w in ("mokakda", "mokadda", "what", "which",
                                 "balanna", "wisthara")):
        return pick("AI model එක: ", "AI model eka: ",
                    "AI model: ") + model.status()
    if "status" in words and any(
            w in lower for w in ("mokakda", "what", "balanna", "check")):
        if is_online():
            return pick("Online. සියලුම commands වැඩ කරනවා.",
                        "Online. Siyaluma commands wada karanawa.",
                        "Online. All commands are available.")
        return pick(
            "Offline. ඒත් මගේ ප්‍රධාන වැඩ සියල්ල වැඩ කරනවා.",
            "Offline. Eth mage pradhana wada siyalla wada karanawa.",
            "Offline. Core commands still work.")
    if ("udaw" in lower or "උදව්" in lower) and "puluwanda" not in lower \
            and "පුළුවන්ද" not in lower:
        return HELP[lang]

    # --- conversation: rule brain first, then plugged-in model ---
    answer = brain.reply(text, lang)
    if answer:
        return answer
    return model.generate(text, lang)
