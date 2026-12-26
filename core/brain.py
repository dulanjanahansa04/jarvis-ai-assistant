"""Offline rule-based brain - the default JARVIS mind.

This is what makes JARVIS complete with NO API key, NO model download
and NO internet (the 404/DLL pain from the ChatGPT days must never
block the assistant again). It answers everyday Sinhala / Singlish /
English conversation with rules. A real AI model can be plugged in
later through core/model.py without touching this file or the core.
"""

import re

from core import clock, language, memory

_GREETINGS = {
    "hello", "hi", "hey", "ayubowan", "ආයුබෝවන්", "හායි",
    "suba udasanak", "suba dawasak", "good morning", "good evening",
    "good night", "suba raathriyak", "suba rathriyak",
    "suba sandawak", "සුබ උදෑසනක්", "සුබ දවසක්", "සුබ රාත්‍රියක්",
    "සුබ සැන්දෑවක්",
}
_THANKS = ("thanks", "thank you", "sthuthi", "ස්තුතියි")
_HOW_ARE_YOU = ("kohomada", "kohomdha", "how are you", "කොහොමද", "kohoma da",
                "oyata kohomada", "oya kohomada", "ඔයාට කොහොමද",
                "ඔයා කොහොමද")
# "I'm fine / great" answers, e.g. Dulanjan's live-test "Hodai".
_FINE = {"hodai", "hondai", "hodaai", "niyamayi", "niyamai", "supiri",
         "maru", "ela", "fine", "good", "great", "i am fine",
         "i'm fine", "mamath hodai", "mama hodai", "හොඳයි", "නියමයි",
         "සුපිරි", "මමත් හොඳයි"}
_BYE = ("bye", "parissamin inna", "parissamin yanna", "see you",
        "good bye", "goodbye", "පරිස්සමින් ඉන්න", "පරිස්සමින් යන්න",
        "ayeth hamuwemu", "ආයෙත් හමුවෙමු")
_WHO_ARE_YOU = ("oya kawda", "oya kawuda", "who are you", "ඔයා කවුද",
                "oya mokakda", "oyage nama mokakda", "oyage nama mokadda",
                "your name", "ඔයාගේ නම මොකක්ද", "ඔයාගේ නම")
_WHAT_DO_YOU_DO = ("oya mokakda karanne", "oya monawada karanne",
                   "mokakda oya karanne", "what do you do",
                   "ඔයා මොකක්ද කරන්නේ", "ඔයා මොනවද කරන්නේ")
_WHAT_CAN_YOU_DO = ("mokakda karanna puluwan", "what can you do",
                    "karanna puluwan dewal", "karanna puluwan monawada",
                    "puluwan dewal monawada", "udaw karanna puluwanda",
                    "mata udaw karanna", "can you help",
                    # Dulanjan's 2026-12-26 screenshot wording:
                    # "Oyata monada karanna puluwan?" got the fallback.
                    "oyata monada karanna puluwan",
                    "monada karanna puluwan",
                    "oyata monawada karanna puluwan",
                    "monawada karanna puluwan",
                    "oyata mokakda karanna puluwan",
                    "ඔයාට මොනවද කරන්න පුළුවන්",
                    "මොනවද කරන්න පුළුවන්",
                    "කරන්න පුළුවන් දේවල්", "මට උදව් කරන්න පුළුවන්ද")
_SMART = ("oya smart da", "oya smartda", "are you smart", "oya dakshada",
          "ඔයා දක්ෂද")
_LOVE = ("mata adarei", "mama oyata adarei", "i love you", "adarei",
         "මට ආදරෙයි", "මම ඔයාට ආදරෙයි")
_JOKE = ("joke ekak", "tell me a joke", "හිනා යන්න", "joke",
         "විහිළුවක්")
_STORY = ("kathawak kiyanna", "kathawak", "tell me a story", "කතාවක්")
_SONG = ("sinduwak", "sindu ekak", "song ekak", "sing a song",
         "ගීතයක්", "සින්දුවක්")
_HAPPY = ("mama sathutui", "mata sathutui", "mama sathutin",
          "harima sathutui", "i am happy", "i'm happy",
          "මම සතුටුයි", "මට සතුටුයි")
_SAD = ("mama dukai", "mata dukai", "mama dukin", "i am sad",
        "i'm sad", "මම දුකයි", "මට දුකයි")
_TIRED = ("mata mahansi", "mama mahansi", "harima mahansi",
          "i am tired", "i'm tired", "මට මහන්සි")
_NAME_ASK = ("mage nama mokakda", "mage nama mokadda", "what is my name",
             "මගේ නම මොකක්ද")


def _day_part_reply(lang):
    hour = clock.now().hour  # Dubai time, not server UTC
    # Late night is not evening: at 22:xx "ayubowan" must not be
    # answered "Suba sandawak" (interface test 2026-12-26).
    if hour >= 21 or hour < 5:
        return language.pick(lang, "සුබ රාත්‍රියක්", "Suba rathriyak",
                             "Good night")
    if hour < 12:
        return language.pick(lang, "සුබ උදෑසනක්", "Suba udasanak",
                             "Good morning")
    if hour < 18:
        return language.pick(lang, "සුබ දවසක්", "Suba dawasak",
                             "Good afternoon")
    return language.pick(lang, "සුබ සැන්දෑවක්", "Suba sandawak",
                         "Good evening")


# An explicit greeting is echoed as-is, whatever the clock says:
# "suba rathriyak" at any hour gets "Suba rathriyak" back, never
# a day-part greeting that contradicts what Dulanjan just said.
_EXPLICIT_GREETINGS = {
    "suba rathriyak": ("සුබ රාත්‍රියක්", "Suba rathriyak", "Good night"),
    "suba raathriyak": ("සුබ රාත්‍රියක්", "Suba rathriyak", "Good night"),
    "good night": ("සුබ රාත්‍රියක්", "Suba rathriyak", "Good night"),
    "සුබ රාත්‍රියක්": ("සුබ රාත්‍රියක්", "Suba rathriyak", "Good night"),
    "suba udasanak": ("සුබ උදෑසනක්", "Suba udasanak", "Good morning"),
    "good morning": ("සුබ උදෑසනක්", "Suba udasanak", "Good morning"),
    "සුබ උදෑසනක්": ("සුබ උදෑසනක්", "Suba udasanak", "Good morning"),
    "suba dawasak": ("සුබ දවසක්", "Suba dawasak", "Good day"),
    "සුබ දවසක්": ("සුබ දවසක්", "Suba dawasak", "Good day"),
    "suba sandawak": ("සුබ සැන්දෑවක්", "Suba sandawak", "Good evening"),
    "good evening": ("සුබ සැන්දෑවක්", "Suba sandawak", "Good evening"),
    "සුබ සැන්දෑවක්": ("සුබ සැන්දෑවක්", "Suba sandawak", "Good evening"),
}


def reply(text, lang=None):
    """Answer small-talk, or return None if the brain has no answer."""
    lang = lang or language.detect(text)
    lower = text.strip().lower().strip("?.! ")
    name = memory.recall("name") or memory.recall("nama")
    suffix = (", " + name) if name else ""

    if lower in _GREETINGS or lower.startswith(
            ("hello", "hi ", "hey", "ayubowan", "ආයුබෝවන්")):
        explicit = _EXPLICIT_GREETINGS.get(lower)
        greet = (language.pick(lang, *explicit) if explicit
                 else _day_part_reply(lang))
        return language.pick(
            lang,
            "%s%s. මම JARVIS. ඔබට කොහොමද උදව් කරන්න පුළුවන්?" % (greet, suffix),
            "%s%s. Mama JARVIS. Oyata kohomada udaw karanna puluwan?"
            % (greet, suffix),
            "%s%s. I'm JARVIS. How can I help?" % (greet, suffix),
        )
    if lower in {"ehema nemei", "nemei", "nemei nemei"}:
        return language.pick(
            lang, "හරි, එහෙනම් හරි එක කියන්න, මම හදාගන්නම්.",
            "Hari, ehenam hari eka kiyanna, mama hadagannam.",
            "Okay, tell me the correct one and I'll fix it.")
    if lower in {"ow", "hari", "epa", "ok", "okay", "yes", "no",
                 "hari hari", "ela", "ela ela", "supiri wada",
                 "ඔව්", "හරි", "එපා"}:
        return language.pick(
            lang,
            "හරි%s. තව මොනවා හරි ඕනද?" % suffix,
            "Hari%s. Thawa monawa hari oneda?" % suffix,
            "Okay%s. Anything else?" % suffix,
        )
    if any(p in lower for p in _THANKS) and not re.search(
            r"\bsthuthi\s+kiyanna\s+one\b", lower):
        return language.pick(
            lang,
            "ඔබව සාදරයෙන් පිළිගන්නවා%s. තව මොනවා හරි ඕනද?" % suffix,
            "Hari%s, kamak na. Thawa monawa hari oneda?" % suffix,
            "You're welcome%s. Anything else?" % suffix,
        )
    if lower in _FINE or lower.startswith(("hodai", "hondai", "niyamayi",
                                           "හොඳයි")):
        return language.pick(
            lang,
            "ඒක අහන්න ලැබීම සතුටක්%s. අද මම ඔබට මොනවද කරලා දෙන්නේ?"
            % suffix,
            "Eka ahanna labima sathutak%s. Ada mama oyata monawada "
            "karala denne?" % suffix,
            "Glad to hear that%s. What can I do for you today?" % suffix,
        )
    if any(p in lower for p in _HAPPY):
        return language.pick(
            lang,
            "ඒක අහන්න මටත් සතුටුයි%s! 😊 මොකක්ද සතුටට හේතුව?"
            % suffix,
            "Eka ahanna matath sathutui%s! 😊 Mokakda sathuta "
            "hethuwa?" % suffix,
            "That makes me happy too%s! 😊 What's the good news?"
            % suffix)
    if any(p in lower for p in _SAD):
        return language.pick(
            lang,
            "අයියෝ%s, මම ඉන්නවා ඔබ එක්ක. මොකද වුණේ? කියන්න, "
            "අහගෙන ඉන්නම්." % suffix,
            "Aiyo%s, mama innawa oya ekka. Mokada une? Kiyanna, "
            "ahagena innam." % suffix,
            "I'm here with you%s. What happened? Tell me, "
            "I'm listening." % suffix)
    if any(p in lower for p in _TIRED):
        return language.pick(
            lang,
            "ටිකක් විවේක ගන්න%s. වතුර ටිකක් බීලා, පුළුවන් නම් "
            "ටික වෙලාවක් ඇස් පියාගන්න." % suffix,
            "Tikak rest ekak ganna%s. Wathura tikak bila, "
            "puluwan nam tika welawak as piyaganna." % suffix,
            "Take a little rest%s. Drink some water and close "
            "your eyes for a bit if you can." % suffix)
    if any(p in lower for p in _BYE):
        # Bare "bye" is Dulanjan's Singlish shorthand (same as
        # bare "status"); a full English farewell stays English.
        bye_lang = (language.SINGLISH if lower in ("bye", "bye bye")
                    else lang)
        return language.pick(
            bye_lang,
            "පරිස්සමින් ඉන්න%s. ආයෙත් හමුවෙමු!" % suffix,
            "Parissamin inna%s. Ayeth hamuwemu!" % suffix,
            "Take care%s. See you again!" % suffix,
        )
    # Only a greeting about JARVIS himself - "Dubai wala ada
    # weather eka kohomada?" contains kohomada too, but that is
    # a real question for the brain/tools, not small talk.
    if lower in _HOW_ARE_YOU or lower.startswith(
            ("oyata kohomada", "oya kohomada", "how are you",
             "ඔයාට කොහොමද", "ඔයා කොහොමද")):
        return language.pick(
            lang,
            "මම හොඳින්, ස්තුතියි. ඔබ කොහොමද?",
            "Mama hodai, sthuthi. Oya kohomada?",
            "I'm doing well, thanks. How are you?",
        )
    if any(p in lower for p in _WHO_ARE_YOU) and not any(
            p in lower for p in _WHAT_DO_YOU_DO):
        return language.pick(
            lang,
            "මම JARVIS, ඔබේ පෞද්ගලික සහායකයා. මගේ මතකය ඔබේමයි; "
            "'privacy' කියලා ඇහුවොත් විස්තර කියන්නම්.",
            "Mama JARVIS, oyage personal assistant. Mage mathaka "
            "oyagemai; 'privacy' kiyala ahuwoth wisthara kiyannam.",
            "I'm JARVIS, your private personal assistant. My memory "
            "is yours; ask 'privacy' for the details.",
        )
    if any(p in lower for p in _WHAT_DO_YOU_DO):
        return language.pick(
            lang,
            "මම ඔබේ පෞද්ගලික සහායකයා%s. වෙලාවයි දිනයයි කියනවා, "
            "සටහන් සහ reminders තියාගන්නවා, ඔබ කියන දේවල් මතක "
            "තියාගන්නවා. Basic දේවල් internet නැතුවත් වැඩ; search, "
            "weather, photo කියවීම සහ AI brain එකට internet ඕනේ." % suffix,
            "Mama oyage personal assistant%s. Welayai dinayai "
            "kiyanawa, satahan saha reminders thiyagannawa, oya "
            "kiyana dewal mathaka thiyagannawa. Basic dewal internet "
            "nathuwath wada; search, weather, photo kiyawima saha AI "
            "brain ekata internet one." % suffix,
            "I'm your personal assistant%s. I tell the time and "
            "date, keep notes and reminders, and remember what you "
            "tell me. Basic things work offline; search, weather, "
            "photo reading and the AI brain need internet." % suffix,
        )
    if any(p in lower for p in _WHAT_CAN_YOU_DO) and not re.search(
            r"\b(caption|poem|sinduwak|sindu|mila|price|plan|"
            r"liyanna|hadanna|hadala)\b", lower):
        return language.pick(
            lang,
            "මට කරන්න පුළුවන් දේවල්:\n"
            "- වෙලාව සහ දිනය කියන්න ('වෙලාව', 'දිනය')\n"
            "- දේවල් මතක තියාගන්න ('මගේ නම ... මතක තියන්න')\n"
            "- සටහන් දාන්න සහ බලන්න ('සටහන ...', 'සටහන්')\n"
            "- reminders දාන්න සහ බලන්න ('මතක් කරන්න ...')\n"
            "- ගණන් හදන්න ('12 + 5 කීයද')\n"
            "- කතා කරන්න, joke එකක් කියන්න\n"
            "- internet එකෙන් හොයන්න ('හොයන්න: ...')\n"
            "- ඔබ උගන්නන දේවල් ඉගෙන ගන්න ('ඉගෙන ගන්න: ...')\n"
            "- කලින් කතා කරපු දේවල් මතක තියාගන්න ('history බලන්න')\n"
            "- අලුත් feature එකක් ඕනේ නම් code proposal එකක් හදන්න "
            "(ඔබ approve කළොත් විතරයි apply වෙන්නේ)\n"
            "සම්පූර්ණ ලැයිස්තුවට 'උදව්' කියලා type කරන්න.",
            "Mata karanna puluwan dewal:\n"
            "- Welawa saha dinaya kiyanna ('welawa', 'dinaya')\n"
            "- Dewal mathaka thiyaganna ('mage nama ... mathaka "
            "thiyanna')\n"
            "- Satahan danna saha balanna ('satahana ...', 'satahan')\n"
            "- Reminders danna saha balanna ('mathak karanna ...')\n"
            "- Ganan hadanna ('12 + 5 kiyada')\n"
            "- Katha karanna, joke ekak kiyanna\n"
            "- Internet eken hoyanna ('hoyanna: ...')\n"
            "- Oya ugannana dewal igena ganna ('igena ganna: ...')\n"
            "- Kalin katha karapu dewal mathaka thiyaganna "
            "('history balanna')\n"
            "- Aluth feature ekak one nam code proposal ekak hadanna "
            "(oya approve kaloth witharai apply wenne)\n"
            "Sampurna list ekata 'udaw' kiyala type karanna.",
            "Things I can do:\n"
            "- Tell the time and date ('time', 'date')\n"
            "- Remember things ('remember my name is ...')\n"
            "- Save and show notes ('note ...', 'notes')\n"
            "- Save and show reminders ('remind me ...')\n"
            "- Do arithmetic ('12 + 5')\n"
            "- Chat and tell a joke\n"
            "- Look things up online ('search: ...')\n"
            "- Learn what you teach me ('learn: ...')\n"
            "- Remember our past conversations ('history')\n"
            "- Propose new features for my own code (applied only "
            "after you approve)\n"
            "Type 'help' for the full list.",
        )
    if any(p in lower for p in _SMART):
        return language.pick(
            lang,
            "මම තාම ඉගෙන ගන්න ගමන්%s. ඔබ මට කියන දේවල් මතක "
            "තියාගෙන, ටිකෙන් ටික දක්ෂ වෙනවා." % suffix,
            "Mama thama igena ganna gaman%s. Oya mata kiyana dewal "
            "mathaka thiyagena, tiken tika daksha wenawa." % suffix,
            "I'm still learning%s. I remember what you tell me and "
            "get smarter little by little." % suffix,
        )
    if any(p in lower for p in _LOVE):
        return language.pick(
            lang,
            "ස්තුතියි%s, ඒක අහන්න සතුටක්. මම හැමදාම ඔබේ පැත්තේ "
            "ඉන්නවා, උදව් කරන්න ලෑස්තියි." % suffix,
            "Sthuthi%s, eka ahanna sathutak. Mama hamadama oyage "
            "paththe innawa, udaw karanna lasthiyi." % suffix,
            "Thank you%s, that's kind. I'm always on your side and "
            "ready to help." % suffix,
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
    if any(p in lower for p in _SONG):
        # Original short song, text only - never a copyrighted
        # lyric, and never the teach fallback when API is down.
        return language.pick(
            lang,
            "මමම හදපු පුංචි ගීතයක්:\n"
            "උදේ හිරු එළිය වැටෙන වෙලාවේ,\n"
            "හිතේ හීනයක් පිපෙනවා වගේ,\n"
            "ටිකෙන් ටික යන මේ ගමනේ,\n"
            "ඔබේ හිනාවයි මගේ එළියේ. 🎵\n"
            "(මට කටහඬින් ගායනා කරන්න බැහැ, වචන විතරයි.)",
            "Mama hadapu punchii sinduwak:\n"
            "Ude hiru eliya watena welawe,\n"
            "Hithe heenayak pipenawa wage,\n"
            "Tiken tika yana me gamane,\n"
            "Oyage hinawai mage eliye. 🎵\n"
            "(Mata katahadin gayana karanna ba, wachana "
            "witharai.)",
            "A little song I made up:\n"
            "When the morning sunlight falls,\n"
            "Like a dream blooming in the heart,\n"
            "Step by step along this road,\n"
            "Your smile is my light. 🎵\n"
            "(I can't sing aloud, words only.)",
        )
    if "poem" in lower or "kaviyak" in lower or "කවියක්" in lower:
        return language.pick(
            lang,
            "පුංචි කවියක්:\nහිරු නැගෙන උදෑසනේ,\n"
            "හීනයක් හිතේ පිපේ,\nටිකෙන් ටික යන ගමනේ,\n"
            "ජය ඔබේ අතේ තිබේ.",
            "Punchii kaviyak:\nHiru nagena udasane,\n"
            "Heenayak hithe pipe,\nTiken tika yana gamane,\n"
            "Jaya oyage athe thibe.",
            "A little poem:\nAt sunrise, a dream blooms,\n"
            "Step by step on the road,\nVictory is in "
            "your hands.")
    if any(p in lower for p in _JOKE):
        return language.pick(
            lang,
            "Computer එක doctor කෙනෙක් ගාවට ගියා. ඇයි? Virus එකක් "
            "හැදිලා! 😄",
            "Computer eka doctor kenek gawata giya. Ai? Virus ekak "
            "hadila! 😄",
            "Why did the computer go to the doctor? It had a virus! 😄",
        )
    if any(p in lower for p in _STORY):
        return language.pick(
            lang,
            "එකෝමත් එක කාලෙක, පුංචි ගමක හිටියා තමන්ගේම සහායකයෙක් "
            "හදන්න හීන දැකපු තරුණයෙක්. එයා ටිකෙන් ටික, දවසින් දවස "
            "ඒ හීනය හැබෑ කළා. ඒ තරුණයා ඔබයි%s. කතාව තාම ඉවර නැහැ."
            % suffix,
            "Ekomath eka kaleka, punchii gamaka hitiya thamangema "
            "sahayakayek hadanna heena dakapu tharunayek. Eya tiken "
            "tika, dawasin dawasa e heenaya haba kala. E tharunaya "
            "oyai%s. Kathawa thama iwara na." % suffix,
            "Once there was a young man in a small village who "
            "dreamed of building his own assistant. Little by "
            "little, day by day, he made it real. That young man is "
            "you%s. The story isn't finished yet." % suffix,
        )
    # Word arithmetic: "250 saha 175 ekathu karala denna",
    # "1000 n 250 adu karanna".
    word_math = re.search(
        r"\b(\d+(?:\.\d+)?)\s+n\s+(\d+(?:\.\d+)?)\s+(adu)\b",
        lower)
    if not word_math:
        word_math = re.search(
            r"\b(\d+(?:\.\d+)?)\s+(?:saha|and)\s+"
            r"(\d+(?:\.\d+)?)\s+(ekathu|adu)\b", lower)
    if not word_math:
        word_math = re.search(
            r"\b(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(ekathu)\b",
            lower)
    if word_math:
        a, b = float(word_math.group(1)), float(word_math.group(2))
        result = a + b if word_math.group(3) == "ekathu" else a - b
        shown = str(int(result)) if result == int(result) else ("%g" % result)
        return language.pick(lang, "පිළිතුර %s." % shown,
                             "Pilithura %s." % shown,
                             "The answer is %s." % shown)
    # Simple arithmetic, fully offline, chained too: "3 * 3 * 3".
    expr = re.search(
        r"\d+(?:\.\d+)?(?:\s*[+\-*/x]\s*\d+(?:\.\d+)?)+", lower)
    if expr:
        tokens = re.findall(r"\d+(?:\.\d+)?|[+\-*/x]", expr.group(0))
        # x and / first, then + and - (normal precedence).
        values = [float(tokens[0])]
        ops = []
        for i in range(1, len(tokens), 2):
            op, num = tokens[i], float(tokens[i + 1])
            if op in ("*", "x", "/"):
                if op == "/" and num == 0:
                    return language.pick(
                        lang, "බිංදුවෙන් බෙදන්න බැහැ.",
                        "Binduwen bedanna ba.",
                        "You can't divide by zero.")
                values[-1] = values[-1] * num if op != "/" else values[-1] / num
            else:
                ops.append(op)
                values.append(num)
        result = values[0]
        for op, num in zip(ops, values[1:]):
            result = result + num if op == "+" else result - num
        shown = str(int(result)) if result == int(result) else ("%g" % result)
        return language.pick(
            lang, "පිළිතුර %s." % shown, "Pilithura %s." % shown,
            "The answer is %s." % shown)
    return None


def fallback(text, lang=None):
    """Honest reply when nothing matched and no AI model is plugged in."""
    lang = lang or language.detect(text)
    return language.pick(
        lang,
        "ඒක මට තාම තේරෙන්නේ නැහැ, ඒත් මම ඉගෙන ගන්න ගමන්. "
        "මට උගන්නන්න: 'පිළිතුර: <ඔබේ පිළිතුර>' කියලා type කරන්න, "
        "නැත්නම් 'ඉගෙන ගන්න: ප්‍රශ්නය = පිළිතුර'. මේ වගේ දෙයක් "
        "අහලා බලන්නත් පුළුවන්: 'වෙලාව කීයද', 'ඔයාට කරන්න "
        "පුළුවන් දේවල් මොනවද'. නැත්නම් 'උදව්' කියලා type කරන්න.",
        "Eka mata thama therenne na, eth mama igena ganna gaman. "
        "Mata ugannanna: 'uththare: <oyage uththare>' kiyala type "
        "karanna, nathnam 'igena ganna: prashnaya = uththare'. "
        "Me wage deyak ahala balannath puluwan: 'welawa kiyada', "
        "'oyata karanna puluwan dewal monawada'. Nathnam 'udaw' "
        "kiyala type karanna.",
        "I don't understand that yet, but I'm learning. Teach me: "
        "type 'answer: <your answer>', or 'learn: question = "
        "answer'. You can also try: 'what time is it', 'what can "
        "you do'. Or type 'help'.",
    )
