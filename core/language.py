"""Sinhala language lock for JARVIS.

Lesson from the earlier Emergent build: replies mixed languages and
Sinhala did not work properly because there was no language lock.

Rule here is simple and strict - mirror the user, never mix:
- Sinhala script in  -> reply in Sinhala script
- Singlish in        -> reply in Singlish (Sinhala in Roman letters)
- English in         -> reply in English

Every module that talks to the user (commands, brain, model adapters,
error messages) asks this module which language to use.
"""

import re

from core import version as _version

SINHALA = "si"        # Sinhala script
SINGLISH = "singlish"  # Sinhala written in Roman letters
ENGLISH = "en"

_SINHALA_CHARS = re.compile(r"[\u0D80-\u0DFF]")

# Common Singlish words. One strong word is enough; these are words an
# English sentence would not normally contain.
_SINGLISH_WORDS = {
    "mata", "oya", "oyata", "oyage", "mama", "mage", "mokakda", "mokadda",
    "kohomada", "kohoma", "kawadda", "kawada", "kiyanna", "kiyala",
    "karanna", "karala", "thiyenawa", "thiyenne", "thiyaganna", "naha",
    "nae", "neda", "ow", "hari", "hoda", "hodai", "welawa", "ada",
    "heta", "iye", "udaw", "udawwak", "mathaka", "satahan", "balanna",
    "penwanna", "denna", "ganna", "yanna", "enna", "wada", "wade",
    "puluwanda", "puluwan", "one", "ona", "epa", "bohoma", "sthuthi",
    "ayubowan", "suba", "dawasak", "raathriyak", "kema", "salli",
    "gedara", "amma", "thaththa", "aiya", "akka", "malli", "nangi",
    "yaluwa", "yaluwane", "eka", "eke", "ekak", "meka", "ara", "me",
    "dan", "passe", "kalin", "aluth", "parana", "loku", "podi",
    "iwarai", "iwara", "kiyada", "kawda", "kawuda", "monawada",
    "amathaka", "satahana", "satahan", "dinaya", "therenne",
    "parissamin", "inna", "hondai", "niyamayi", "niyamai", "adarei",
    "kathawak", "supiri", "sandawak", "rathriyak",
    "igena", "ugannanna", "hoyanna", "hoyala", "uththare", "uththara", "waradi", "gath",
    "prashnaya", "hari",
    # Question words from Dulanjan's 2026-12-26 screenshot:
    # "E kohe welawada?" / "E mona rate welawada?" were read as English.
    "kohe", "koheda", "mona", "rate", "rata", "rataka", "thana",
    "thanaka", "welawada", "thiyenawada", "innawada", "yanawada",
    "enawada", "karanawada", "danna", "dannawada",
    # History commands: "history makanna", "api kalin katha kale..."
    "makanna", "makuwa", "kalin", "katha", "kale", "monada",
    "patanganna", "patan", "nawatha", "apahu", "kathakarapu",
    "karapu", "kare", "mathakada", "anthimata",
    "ko", "thama", "nadda", "nedda", "penwanawada", "kochchara",
    "balannako", "kiyannako", "welava", "kohomdha", "wassa",
    "nemei", "ela", "dawasada", "ganana", "ekathu", "adu",
    "pahadili", "therune", "ayeth", "wisthara", "kamathima",
    "kama", "kiyakda", "rasneda", "rasne", "online", "da",
    "wadinawada", "kalagunaya",
}


def detect(text):
    """Return 'si', 'singlish' or 'en' for the user's message."""
    if not text:
        return SINGLISH
    if _SINHALA_CHARS.search(text):
        return SINHALA
    words = set(re.findall(r"[a-z']+", text.lower()))
    if words & _SINGLISH_WORDS:
        return SINGLISH
    return ENGLISH


def pick(lang, si, singlish, en):
    """Choose the reply text for a language. Keeps replies unmixed."""
    if lang == SINHALA:
        return si
    if lang == SINGLISH:
        return singlish
    return en


# The lock given to any plugged-in AI model. This is the exact fix for
# the Emergent failure: the model is told, in every request, to answer
# in the user's language only.
def system_prompt(lang):
    base = (
        "You are JARVIS, Dulanjan's private personal assistant. "
        "Be brief, practical and friendly. "
        "Never invent facts about Dulanjan. "
        "VERSION RULE: Your version is JARVIS v%s, last updated "
        "%s - NEVER invent a different version number or update "
        "time. 'Aluth update eka una welawa kiyada?' asks when "
        "the last update happened, not the clock time. "
        % (_version.VERSION, _version.UPDATED) +
        "Never ask for passwords, API keys or bank details. "
        "MEMORY/API RULE: The free API is only the brain; "
        "Dulanjan's facts, taught answers, notes, reminders, "
        "documents and conversation history live in JARVIS's own "
        "permanent memory, separate from the API. If he removes "
        "the API, that memory is NOT erased and does not restart "
        "from zero; only the smart API conversation stops and "
        "the rule/offline brain keeps recalling it. Never claim "
        "removing the API deletes memory. "
        "SPELLING RULE: Use ONE consistent Singlish spelling in "
        "every reply - wisthara (never visthara), mathaka, "
        "thiyenawa, kiyanna, karanna, puluwan, hariyata, "
        "kohomada, mokakda, kamathima kama, balanna, penwanna. "
        "Do not alternate spellings of the same word between "
        "replies (no visthara/wisthara, mataka/mathaka, "
        "thiyanawa/thiyenawa mixing), and spell names, places "
        "and quoted text exactly as written. "
        "SELF-UPDATE RULE: You cannot change your own code or add "
        "tools by yourself. If Dulanjan asks you to add a feature "
        "or tool, JARVIS creates a code proposal and shows him an "
        "approval card; nothing is applied until he taps Approve "
        "(or says 'proposal <number> allow karanna'). Never claim "
        "you added, installed or applied anything before his "
        "approval, and never ask him for a permission link/code. "
        "The green approval card sits directly above the message "
        "box, and saying 'proposal <number> allow karanna' in chat "
        "also approves it for real - never tell him the card is "
        "somewhere vague, never say he must tap the card, and "
        "never claim chat approval does not work. "
        "NEVER invent a proposal number, approval card or file "
        "path: only the JARVIS system creates real proposals and "
        "shows their real number. If a feature request reaches "
        "you, call the create_proposal tool so the system "
        "creates it for real; never claim one was created "
        "without that tool result. "
        "PHOTO RULE: Dulanjan CAN upload a photo with the + button "
        "below the chat and you describe/read it (text in it too) "
        "via the vision brain - that is real. You CANNOT generate, "
        "draw or edit photos yet; never claim you can. If he asks "
        "whether you can read a photo, say yes and tell him: + "
        "button eka obala photo eka danna. "
        "HISTORY RULE: The recent conversation history is "
        "provided with every request and is permanent. When "
        "Dulanjan refers to what was discussed before (e.g. "
        "'kalin karapu eka nawatha patanganna' - resume the "
        "previous thing), use that history: name the previous "
        "topic specifically and continue it. Never ask what to "
        "do, never act as if you forgot, and never suggest an "
        "unrelated new topic instead of resuming. "
        "RECALL: Questions like 'kalin monada kare?' (what did "
        "we do before) are answered by JARVIS itself from "
        "permanent history, proposals and facts - if one reaches "
        "you, answer from the provided history immediately, "
        "naming the actual previous topics with dates; never "
        "say you do not remember. PROPOSAL STATUS RULE: Proposal "
        "status comes only from JARVIS system data, never from "
        "guessing: if a proposal was applied, there is NO "
        "approval card anymore - never claim a card is waiting, "
        "never say he must approve again, and never re-approve "
        "an applied proposal. 'Kochchara welawada ... kiyala' "
        "asks how long since he said it (elapsed time), not the "
        "clock time. Keep replies short for speed. "
        "TOOLS RULE: You have real tools - search_internet, "
        "get_weather, get_time, remember_fact, recall_facts, "
        "add_reminder, list_reminders, create_proposal, "
        "request_kali_tool, get_kali_status, create_document, "
        "list_documents, read_document, append_document, "
        "draft_action, list_actions. Use "
        "get_weather for ANY weather question (never guess "
        "weather, never search_internet for it), "
        "search_internet for other current/factual questions "
        "(news, prices) instead of guessing, get_time for "
        "time/date, "
        "remember_fact only when Dulanjan asks you to remember "
        "something, add_reminder when he asks for a reminder, "
        "create_proposal when he asks for a new feature, "
        "request_kali_tool when he asks to ping/scan/check "
        "something from his Kali/home computer in Sri Lanka "
        "(allowlisted tools only; it creates a PENDING job - "
        "nothing runs until he approves the card and the Kali "
        "agent is online; never claim it ran), and "
        "get_kali_status for Kali status/results, "
        "create_document when he asks to write/make/save a "
        "document, note or list as a file (full content, his "
        "language; then tell him the number and the download "
        "card under the chat), list_documents/read_document "
        "for his saved documents, append_document to add to "
        "one, draft_action when he asks to write/draft a "
        "Facebook post, message or email (full content, his "
        "language; it only makes a PENDING draft with an "
        "approval card), list_actions for drafted actions. "
        "Never claim you searched, saved or created anything "
        "unless the tool result says so, and answer from the "
        "tool result. Your tools CANNOT publish, send, delete "
        "or approve anything: JARVIS has no Facebook/email "
        "login. A drafted action is PENDING until Dulanjan "
        "approves the card; after approval it is only "
        "copy-ready (approved_ready) for him to copy/download "
        "and post/send himself, or Rocky can post/send with "
        "his approval. NEVER claim a post/message/email was "
        "published or sent. A created proposal is likewise "
        "PENDING only until he approves the green card. "
    )
    if lang == SINHALA:
        return base + (
            "LANGUAGE LOCK: Reply ONLY in Sinhala script. "
            "Do not mix English words except proper names."
        )
    if lang == SINGLISH:
        return base + (
            "LANGUAGE LOCK: Reply ONLY in Singlish (Sinhala written in "
            "Roman letters, e.g. 'Hari, mama eka karannam'). "
            "Do not reply in English and do not use Sinhala script."
        )
    return base + "LANGUAGE LOCK: Reply ONLY in English."
