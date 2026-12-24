"""Offline rule-based brain - the default JARVIS mind.

This is what makes JARVIS complete with NO API key, NO model download
and NO internet (the 404/DLL pain from the ChatGPT days must never
block the assistant again). It answers everyday Sinhala / Singlish /
English conversation with rules. A real AI model can be plugged in
later through core/model.py without touching this file or the core.
"""

import re
from datetime import datetime

from core import language, memory

_GREETINGS = {
    "hello", "hi", "hey", "ayubowan", "ආයුබෝවන්", "හායි",
    "suba udasanak", "suba dawasak", "good morning", "good evening",
    "good night", "suba raathriyak",
}
_THANKS = {"thanks", "thank you", "sthuthi", "bohoma sthuthi", "ස්තුතියි",
           "බොහොම ස්තුතියි"}
_HOW_ARE_YOU = ("kohomada", "how are you", "කොහොමද", "kohoma da")
_WHO_ARE_YOU = ("oya kawda", "oya kawuda", "who are you", "ඔයා කවුද",
                "oya mokakda")
_WHAT_CAN_YOU_DO = ("mokakda karanna puluwan", "what can you do",
                    "oya monawada karanne", "ඔයාට මොනවද කරන්න පුළුවන්")
_JOKE = ("joke ekak", "tell me a joke", "හිනා යන්න", "joke")
_NAME_ASK = ("mage nama mokakda", "what is my name", "මගේ නම මොකක්ද")


def _day_part_reply(lang):
    hour = datetime.now().hour
    if hour < 12:
        return language.pick(lang, "සුබ උදෑසනක්", "Suba udasanak",
                             "Good morning")
    if hour < 18:
        return language.pick(lang, "සුබ දවසක්", "Suba dawasak",
                             "Good afternoon")
    return language.pick(lang, "සුබ සැන්දෑවක්", "Suba sandawak",
                         "Good evening")


def reply(text, lang=None):
    """Answer small-talk, or return None if the brain has no answer."""
    lang = lang or language.detect(text)
    lower = text.strip().lower().strip("?.! ")
    name = memory.recall("name")
    suffix = (", " + name) if name else ""

    if lower in _GREETINGS or lower.startswith(
            ("hello", "hi ", "hey", "ayubowan", "ආයුබෝවන්")):
        greet = _day_part_reply(lang)
        return language.pick(
            lang,
            "%s%s. මම JARVIS. ඔබට කොහොමද උදව් කරන්න පුළුවන්?" % (greet, suffix),
            "%s%s. Mama JARVIS. Oyata kohomada udaw karanna puluwan?"
            % (greet, suffix),
            "%s%s. I'm JARVIS. How can I help?" % (greet, suffix),
        )
    if lower in _THANKS:
        return language.pick(
            lang,
            "ඔබව සාදරයෙන් පිළිගන්නවා. තව මොනවා හරි ඕනද?",
            "Hari, kamak na. Thawa monawa hari oneda?",
            "You're welcome. Anything else?",
        )
    if any(p in lower for p in _HOW_ARE_YOU):
        return language.pick(
            lang,
            "මම හොඳින්, ස්තුතියි. ඔබ කොහොමද?",
            "Mama hodai, sthuthi. Oya kohomada?",
            "I'm doing well, thanks. How are you?",
        )
    if any(p in lower for p in _WHO_ARE_YOU):
        return language.pick(
            lang,
            "මම JARVIS, ඔබේ පෞද්ගලික සහායකයා. මම ඔබේම උපාංගයේ "
            "වැඩ කරනවා, ඔබේ දේවල් පිටතට යවන්නේ නැහැ.",
            "Mama JARVIS, oyage personal assistant. Mama oyagema "
            "device eke wada karanawa, oyage dewal pitata yawanne na.",
            "I'm JARVIS, your private personal assistant. I run on "
            "your own device and don't send your things anywhere.",
        )
    if any(p in lower for p in _WHAT_CAN_YOU_DO):
        return language.pick(
            lang,
            "මට වෙලාව, දිනය, සටහන්, මතක තබා ගැනීම් සහ reminders "
            "කරන්න පුළුවන්. 'උදව්' කියලා type කරන්න.",
            "Mata welawa, dinaya, satahan, mathaka thiyaganna dewal "
            "saha reminders karanna puluwan. 'udaw' kiyala type karanna.",
            "I can do time, date, notes, remembering facts and "
            "reminders. Type 'help' to see everything.",
        )
    if any(p in lower for p in _NAME_ASK):
        if name:
            return language.pick(
                lang, "ඔබේ නම %s." % name, "Oyage nama %s." % name,
                "Your name is %s." % name)
        return language.pick(
            lang,
            "ඔබේ නම මම තාම දන්නේ නැහැ. 'මගේ නම ... මතක තියන්න' "
            "කියලා කියන්න.",
            "Oyage nama mama thama danne na. 'mage nama ... mathaka "
            "thiyanna' kiyala kiyanna.",
            "I don't know your name yet. Tell me: remember my name is ...",
        )
    if any(p in lower for p in _JOKE):
        return language.pick(
            lang,
            "Computer එක doctor කෙනෙක් ගාවට ගියා. ඇයි? Virus එකක් "
            "හැදිලා! 😄",
            "Computer eka doctor kenek gawata giya. Ai? Virus ekak "
            "hadila! 😄",
            "Why did the computer go to the doctor? It had a virus! 😄",
        )
    # Simple arithmetic, fully offline: "12 + 5", "10*3 kiyada"
    match = re.search(r"(\d+(?:\.\d+)?)\s*([+\-*/x])\s*(\d+(?:\.\d+)?)",
                      lower)
    if match:
        a, op, b = float(match.group(1)), match.group(2), float(match.group(3))
        try:
            result = {"+": a + b, "-": a - b, "*": a * b, "x": a * b,
                      "/": (a / b if b else None)}[op]
        except ZeroDivisionError:
            result = None
        if result is None:
            return language.pick(
                lang, "බිංදුවෙන් බෙදන්න බැහැ.", "Binduwen bedanna ba.",
                "You can't divide by zero.")
        shown = ("%g" % result)
        return language.pick(
            lang, "පිළිතුර %s." % shown, "Pilithura %s." % shown,
            "The answer is %s." % shown)
    return None


def fallback(text, lang=None):
    """Honest reply when nothing matched and no AI model is plugged in."""
    lang = lang or language.detect(text)
    return language.pick(
        lang,
        "ඒක මට තාම තේරෙන්නේ නැහැ. 'උදව්' කියලා type කරලා මට "
        "කරන්න පුළුවන් දේවල් බලන්න.",
        "Eka mata thama therenne na. 'udaw' kiyala type karala mata "
        "karanna puluwan dewal balanna.",
        "I don't understand that yet. Type 'help' to see what I can do.",
    )
