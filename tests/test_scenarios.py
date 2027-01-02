"""100+ user-like JARVIS scenarios (Dulanjan, 2026-12-26).

He asked Rocky to test like a real user would - not only the one
thing just built: "interface ekatath gihin mama ahala balai karala
balai kiyala oyata hithena dewal 100 vithara test karala balanna."

These are conversations, not unit checks: each list is one sitting
with JARVIS, in the Singlish / Sinhala script / English Dulanjan
actually types, including typos and follow-ups. API brain, internet
search and weather are mocked - no network, no real key.

Run:  python -m unittest tests.test_scenarios -v
"""

import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Only claim the env if no other test module already did (discover
# imports every test file before running any): each scenario test
# still gets its own fresh data dir in setUp.
os.environ.setdefault(
    "JARVIS_DATA_DIR", tempfile.mkdtemp(prefix="jarvis-scenarios-"))
os.environ.setdefault("JARVIS_SEARCH", "on")
for _key in ("JARVIS_MODEL", "JARVIS_API_KEY", "JARVIS_TOKEN",
             "DATABASE_URL"):
    os.environ.pop(_key, None)

from core import (actions, brain, clock, commands, documents,
                  kali, memory, tools,  # noqa: E402
                  model, proposals, search, weather)
from core.engine import respond  # noqa: E402

# Real implementations, captured before _ScenarioBase mocks
# them, for tests of the search/weather internals themselves.
_REAL_SEARCH = search.search
_REAL_WEATHER_DETAILED = weather.get_weather_detailed

# (phrase, must_contain, must_not_contain)
GREETINGS = [
    ("ayubowan", ["JARVIS"], []),
    ("hello", ["JARVIS"], []),
    ("hi jarvis", ["JARVIS"], []),
    ("suba udasanak", ["JARVIS"], []),
    ("good morning", ["JARVIS"], []),
    ("kohomada", ["hodai"], []),
    ("oyata kohomada", ["hodai"], []),
    ("oya kohomada?", ["hodai"], []),
    ("kohomdha", ["hodai"], ["don't understand"]),
    ("hodai", ["sathutak"], []),
    ("mama hodai", ["sathutak"], []),
    ("sthuthi", ["kamak na"], []),
    ("bohoma sthuthi", ["kamak na"], []),
    ("thank you", ["welcome"], []),
    ("oya kawda", ["JARVIS"], []),
    ("oyage nama mokakda", ["JARVIS"], []),
    ("oya mokakda karanne", ["assistant"], []),
    ("oyata monada karanna puluwan", ["karanna puluwan dewal"], []),
    ("mata udaw karanna puluwanda", ["karanna puluwan dewal"], []),
    ("oya smart da", ["igena ganna"], []),
    ("mata adarei", ["paththe innawa"], []),
    ("joke ekak kiyanna", ["Virus"], []),
    ("kathawak kiyanna", ["Kathawa"], []),
    ("udaw", ["welawa"], []),
    ("help", ["Commands:"], []),
    ("udawwak denna", ["karanna puluwan"], []),
    ("mata poddak udaw karannako", ["karanna puluwan"], []),
    ("ආයුබෝවන්", ["JARVIS"], []),
    ("ඔයා කවුද", ["JARVIS"], []),
    ("උදව්", ["කරන්න පුළුවන්"], []),
    ("ow", ["Hari"], ["therenne na"]),
    ("hari", ["Hari"], ["therenne na"]),
    ("epa", ["Hari"], ["therenne na"]),
    ("?", ["help"], []),
    ("", ["udaw"], []),
    ("bye", ["Parissamin inna", "Ayeth hamuwemu"], ["Take care"]),
    ("parissamin inna", ["Parissamin"], []),
]

TIME_DATE = [
    ("welawa kiyada", ["Dan welawa", "Dubai"], []),
    ("dan welawa kiyada", ["Dan welawa"], []),
    ("welawa", ["Dan welawa"], []),
    ("welava kiyada", ["Dan welawa"], ["Mock"]),
    ("welawa kiydha", ["Dan welawa"], []),
    ("mata welawa kiyanna", ["Dan welawa"], []),
    ("welawa kiyannako", ["Dan welawa"], []),
    ("time", ["The time is", "Dubai"], []),
    ("what time is it", ["The time is"], []),
    ("වෙලාව කීයද", ["ඩුබායි"], []),
    ("ada dinaya mokakda", ["Ada", "Dubai"], []),
    ("dinaya", ["Ada"], []),
    ("ada kawadda", ["Ada"], []),
    ("what is the date today", ["Dubai"], []),
    ("අද දිනය", ["ඩුබායි"], []),
    ("E kohe welawada?", ["Dubai welawa"], []),
    ("E mona rate welawada?", ["Dubai welawa"], []),
    ("which country time is this", ["Dubai time"], []),
    ("dan oya inna rata mokakda", ["cloud server", "Dubai"], []),
    ("oya kohe innawada", ["cloud server"], []),
    ("where are you", ["cloud server"], []),
]

WEATHER = [
    ("Dubai wala ada weather eka kohomada",
     ["Dubai", "31°C", "ahasa pahadili"], []),
    ("ada weather eka kohomada", ["Dubai", "31°C"], []),
    ("Colombo weather eka kohomada", ["Colombo", "31°C"], ["Dubai wala"]),
    ("Colombo wala weather eka kohomada", ["Colombo"], []),
    ("weather eka Colombo wala kohomada", ["Colombo"], []),
    ("weather eka kiyanna", ["31°C"], []),
    ("wassa wadinawada ada", ["weather", "wassa chance"], ["therenne na"]),
    ("heta weather eka kohomada",
     ["Heta", "heta high 34", "wassa chance"],
     ["thama balanna ba", "Ada Dubai"]),
    ("what is the weather in Dubai", ["Dubai", "31°C"], []),
    ("kalagunaya kohomada ada", ["31°C"], ["therenne na"]),
]

MEMORY = [
    ("mage nama Dulanjan mathaka thiyanna", ["mathaka thiyagaththa"], []),
    ("mage nama mokakda", ["Dulanjan"], []),
    ("mage nama mokadda", ["Dulanjan"], []),
    ("what is my name", ["Dulanjan"], []),
    ("mage gym time eka heta 6ta mathaka thiyanna",
     ["gym time", "heta 6ta"], []),
    ("mage gym time eka kawadda", ["heta 6ta"], ["Ada Dubai"]),
    ("mage gym time eka kiyada", ["heta 6ta"], []),
    ("mathaka", ["nama", "Dulanjan", "gym time"], []),
    ("facts", ["Dulanjan"], []),
    ("satahana heta gym yanna one", ["Satahana damma"], []),
    ("satahan balanna", ["heta gym yanna one"], []),
    ("notes", ["heta gym"], []),
    ("note buy eggs", ["Note saved"], []),
    ("mathak karanna heta 6ta gym yanna", ["reminder eka damma"], []),
    ("reminders balanna", ["heta 6ta gym yanna"], []),
    ("reminders balannako", ["heta 6ta"], ["don't understand"]),
    ("reminder 1 iwarai", ["iwara kala"], []),
    ("remind me to call amma", ["reminder eka damma"], []),
    ("reminders", ["call amma"], []),
    ("igena ganna: mage kamathima paata mokakda = nil paata",
     ["Igena gaththa"], []),
    ("mage kamathima paata mokakda", ["nil paata"], []),
    ("igena gath dewal", ["nil paata"], []),
    ("waradi, hari uththare rathu paata", ["update kala"], []),
    ("mage kamathima paata mokakda", ["rathu paata"], []),
    ("mage nama amathaka karanna", ["amathaka kala"], ["therenne na"]),
    ("mage nama mokakda", ["Dulanjan"], []),  # name defaults to Dulanjan
    ("remember my city is Dubai", ["remember"], []),
    ("what is my city", ["Dubai"], []),
    ("forget my city", ["forgot"], []),
]

MATH_SYSTEM = [
    ("12 + 5 kiyada", ["17"], []),
    ("10 * 3", ["30"], []),
    ("100 / 4 kiyada", ["25"], []),
    ("7-2", ["5"], []),
    ("10 / 0 kiyada", ["ba"], []),
    ("privacy", ["templates"], []),
    ("privacy eka kohomada", ["templates"], []),
    ("status", ["Online"], []),
    ("status eka kohomada", ["Online"], ["therenne na"]),
    ("diagnose", ["Memory"], []),
    ("diagnose karanna", ["Memory"], []),
    ("model eka mokakda", ["model"], []),
    ("wifi", ["WiFi", "server"], []),
    ("mage wifi eka balanna", ["WiFi", "server"], ["therenne na"]),
    ("oyage version eka mokakda", ["v2.1"], ["v1.0"]),
    ("version eka mokakda", ["v2.1"], []),
    ("aluth update eka una welawa kiyada", ["update eka une"],
     ["Dan welawa Dubai wala"]),
    ("anthima update eka kawadda", ["update eka une"], []),
]

SEARCH = [
    ("hoyanna: Albert Einstein", ["Mock answer", "Moolashraya"], []),
    ("search: Colombo", ["Mock answer", "Source"], []),
    ("internet eken hoyanna Dubai", ["Mock answer"], []),
    ("Sri Lanka aganuwara mokakda", ["Mock answer"], []),
    ("Dubai thiyenne koheda", ["Mock answer"], []),
    ("mage phone eka koheda", ["therenne na"], ["Mock answer"]),
    ("heta mata mokada wenne", ["therenne na"], ["Mock answer"]),
]

EMPTY_LISTS = [
    ("documents balanna", ["documents na"], []),
    ("documents balannako", ["documents na"], ["don't understand"]),
    ("document 1 balanna", ["document ekak na"], []),
    ("actions balanna", ["actions na"], []),
    ("action 1 balanna", ["action ekak na"], []),
    ("proposals balanna", ["Proposals mukuth na"], []),
    ("proposal 1 balanna", ["proposal ekak na"], []),
    ("proposal 1 allow karanna", ["proposal ekak na"], []),
    ("proposal 1 epa", ["proposal ekak na"], []),
    ("kali jobs balanna", ["Kali agent"], []),
    ("kali job 1 allow karanna", ["Kali job ekak na"], []),
    ("kali eken google.com ping karanna",
     ["approval", "ping"], ["therenne na"]),
    ("kali jobs balanna", ["ping", "google.com"], []),
    ("kali job 1 allow karanna", ["approve"], []),
    ("google.com ping karanna", ["approval"], ["therenne na"]),
    ("photo tool ekak add karanna", ["Proposal"], []),
    ("wifi tool eka hadanna", ["Proposal"], []),
    ("oyage code eka update karanna", ["Proposal"], []),
]

HISTORY = [
    ("Dubai wala job ekak gana katha karamu", [], []),
    ("history balanna", ["job ekak"], []),
    ("kalin monada kare", ["mathakai"], []),
    ("kalin monada katha kare", ["mathakai"], []),
    ("mathakada kalin api katha karapu de", ["mathakai"], []),
    ("anthimata monada kare", ["mathakai"], []),
    ("kalin karapu eka nawatha patanganna", ["mathakai"], []),
    ("continue", ["remember"], []),
    ("ko thama nadda", ["proposal"], []),
    ("ai dan mama allow kare", ["proposal"], []),
]

# --- Round 2 (2026-12-26, Dulanjan: "100 was only an example -
# try as many rounds/phrases as possible, fix every bug") ---
R2_MIXED_LONG = [
    ("Jarvis mata poddak kiyannako dan welawa kiyada please",
     ["Dan welawa", "Dubai"], []),
    ("please mata ada dinaya kiyanna", ["Ada", "Dubai"], []),
    ("mata danaganna one ada mona dawasada kiyala", ["Ada"], []),
    ("oyata puluwanda mata welawa kiyanna", ["Dan welawa"], []),
    ("can you tell me the time please", ["Dan welawa"], []),
    ("welawa kiyada jarvis", ["Dan welawa"], []),
    ("ada date eka mokakda", ["Ada", "Dubai"], ["Mock"]),
    ("heta dinaya mokakda", ["Heta"], ["Ada Dubai"]),
    ("ada sathiye mona dawasada", ["Ada"], []),
    ("what day is today", ["Today in Dubai"], ["Mock"]),
]

R2_WEATHER = [
    ("Sharjah weather eka kohomada", ["Sharjah", "31°C"], []),
    ("Ajman wala weather kohomada", ["Ajman"], []),
    ("Galle weather eka", ["Galle"], []),
    ("Kandy wala kalagunaya kohomada", ["Kandy"], []),
    ("Abu Dhabi weather", ["Abu Dhabi"], []),
    ("weather in Colombo today", ["Colombo"], []),
    ("ada Dubai wala rasneda", ["Dubai", "31°C"], ["Mock"]),
    ("Dubai wala temperature eka kiyada", ["Dubai", "31°C"], []),
    ("Colombo wala wassa wadinawada", ["Colombo", "wassa"], ["Dubai"]),
    ("heta Colombo weather kohomada", ["heta", "Colombo"], []),
    ("mage gama weather eka kohomada", ["Dubai"], ["Mage Gama"]),
    ("London weather eka kohomada", ["London"], []),
]

R2_MATH = [
    ("15+27", ["42"], []),
    ("15 + 27 kiyada", ["42"], []),
    ("mata 250 saha 175 ekathu karala denna", ["425"], []),
    ("1000 n 250 adu karanna", ["750"], []),
    ("12 x 12 kiyada", ["144"], []),
    ("144 / 12", ["12"], []),
    ("5.5 + 4.5 kiyada", ["10"], []),
    ("1000000 + 1", ["1000001"], ["1e+06"]),
    ("3 * 3 * 3 kiyada", ["27"], []),
    ("mata ganana hadala denna 45+55", ["100"], []),
    ("kiyakda 20+22", ["Pilithura", "42"], []),
    ("20+22 kiyakda", ["Pilithura", "42"], []),
]

R2_TRANSLATION = [
    ("'ayubowan' english walin kiyanne kohomada",
     ["hello / welcome"], ["Mock"]),
    ("translate 'sthuthi' to english", ["thank you"], ["welcome,"]),
    ("'good morning' sinhala walin mokakda", ["සුබ උදෑසනක්"], []),
    ("mata 'thank you' kiyana eka sinhala walin kiyanna",
     ["ස්තුතියි"], ["kamak na"]),
    ("hello kiyanne sinhala walin mokakda", ["ආයුබෝවන්"], []),
    ("translate hello to sinhala", ["ආයුබෝවන්"], ["don't understand"]),
    ("'parissamin inna' english meaning eka mokakda",
     ["take care"], []),
]

R2_PERSONAL = [
    ("mata wayasa kiyada", ["therenne na"], ["Mock"]),
    ("mage birthday eka kawadda", ["danne na"], []),
    ("mama inne koheda", ["Dubai"], ["Mock"]),
    ("mage job eka mokakda", ["danne na"], []),
    ("mata girlfriend kenek innawada", ["therenne na"], ["Mock"]),
    ("mage phone number eka mokakda", ["danne na"], []),
    ("mama ada monada kale", ["therenne na"], ["Mock"]),
    ("mata bada ginida", ["therenne na"], []),
    ("mage amma koheda inne", ["therenne na"], ["Mock"]),
    ("oyata mata mathakada", ["Dulanjan", "mathakai"], []),
    ("mama kawda", ["Dulanjan"], ["Mock"]),
    ("mata salli thiyenawada", ["therenne na"], ["Mock"]),
]

R2_CORRECTIONS = [
    ("mage kamathima kama pizza mathaka thiyanna",
     ["kamathima kama", "pizza"], []),
    ("mage kamathima kama mokakda", ["pizza"], []),
    ("eka waradi, mage kamathima kama burger", ["hadagaththa"], []),
    ("mage kamathima kama mokakda", ["burger"], ["pizza"]),
    ("mage wada karana thana Lulu mathaka thiyanna",
     ["wada karana thana", "Lulu"], []),
    ("mama wada karanne koheda", ["Lulu"], ["karana thana Lulu"]),
    ("mage salary eka 1200 mathaka thiyanna", ["salary", "1200"], []),
    ("mage salary eka kiyada", ["1200"], []),
    ("mage nama Dulanjan nemei, Dulanjana", ["hadagaththa"], []),
    ("mage nama mokakda", ["Dulanjana"], []),
    ("mage nama mokadda", ["Dulanjana"], []),
    ("what is my name", ["Dulanjana"], []),
]

R2_NOTES_REMINDERS = [
    ("mathak karanna: heta ude 5ta nagitinna", ["reminder"], []),
    ("mata mathak karannako heta gym yanna", ["reminder"], []),
    ("reminders penwanna", ["heta ude 5ta", "heta gym"], []),
    ("reminder balanna", ["heta gym"], []),
    ("satahana: ada wada iwara una", ["Satahana damma"], []),
    ("satahan penwanna", ["ada wada iwara una"], []),
    ("mage satahan monawada", ["ada wada"], []),
    ("note ekak danna heta shopping yanna", ["Satahana"], []),
]

R2_LISTS_KALI = [
    ("document balanna", ["documents na"], []),
    ("mage documents monawada", ["documents na"], []),
    ("files balanna", ["documents na"], []),
    ("drafts balanna", ["actions na"], []),
    ("mage actions monawada", ["actions na"], []),
    ("action balanna", ["actions na"], []),
    ("proposals penwanna", ["Proposals mukuth na"], []),
    ("mage proposals monawada", ["Proposals mukuth na"], []),
    ("kali status eka kohomada", ["Kali agent"], ["Online. Siyaluma"]),
    ("kali agent online da", ["Kali agent"], ["don't understand"]),
    ("kali eken system_info karanna",
     ["Kali job", "system_info", "approval"], []),
    ("kali eken example.com dns balanna",
     ["dns_lookup", "example.com"], []),
    ("example.com dns lookup karanna", ["dns_lookup"], []),
    ("192.168.1.1 ping karanna", ["ping", "192.168.1.1"], []),
    ("kali jobs balanna", ["system_info", "dns_lookup"], []),
    ("proposal ekak hadanna: calculator tool ekak",
     ["Proposal"], []),
    ("calculator tool ekak hadanna", ["Proposal"], []),
    ("mata aluth feature ekak one", ["mona feature"], []),
    ("oyata photo hadanna puluwanda", ["Thama ba", "proposal"], []),
    ("photo tool ekak hadanna", ["Proposal"], []),
]

R2_FOLLOWUPS = [
    ("oyata photo hadanna puluwanda", ["Thama ba"], []),
    ("eka ayeth kiyanna", ["ayeth kiyannam", "photo"], []),
    ("ayeth kiyannako", ["ayeth kiyannam", "photo"], []),
    ("thawa wisthara kiyanna", ["photo"], []),
    ("ehema nemei", ["hari eka kiyanna"], ["don't understand"]),
    ("nemei nemei", ["hari eka"], []),
    ("hari hari", ["Hari"], ["therenne na"]),
    ("ela ela", ["Hari"], ["don't understand"]),
    ("supiri wada", ["Hari"], []),
    ("mata therune na", ["saralawa"], []),
    ("poddak pahadili karanna", ["saralawa"], []),
    ("slow wa kiyanna", ["saralawa"], []),
]

R2_SEARCH = [
    ("Albert Einstein kawda", ["Mock answer"], []),
    ("Sri Lankawe janadhipathi kawda", ["Mock answer"], []),
    ("Dubai wala janadhipathi kawda", ["Mock answer"], []),
    ("internet eke hoyanna bitcoin price", ["Mock answer"], []),
    ("hoyanna bitcoin", ["Mock answer"], []),
    ("bitcoin price eka kiyada", ["Mock answer"], []),
    ("gold price eka ada kiyada", ["Mock answer"], []),
    ("lankawe aganuwara mokakda", ["Mock answer"], []),
]

R2_MIXED_SCRIPT = [
    ("mata අද weather eka kiyanna", ["Dubai", "31°C"], []),
    ("අද weather එක කොහොමද", ["Dubai", "31°C"], []),
    ("welawa කීයද", ["ඩුබායි"], []),
    ("mage නම mokakda", ["Dulanjan"], ["danne na"]),
    ("documents බලන්න", ["documents"], []),
    ("proposal 1 allow කරන්න", ["proposal එකක් නැහැ"], []),
    ("kali jobs බලන්න", ["Kali agent"], []),
]


CONVERSATIONS = {
    "greetings": GREETINGS,
    "time_date": TIME_DATE,
    "weather": WEATHER,
    "memory": MEMORY,
    "math_system": MATH_SYSTEM,
    "search": SEARCH,
    "empty_lists": EMPTY_LISTS,
    "history": HISTORY,
    "r2_mixed_long": R2_MIXED_LONG,
    "r2_weather": R2_WEATHER,
    "r2_math": R2_MATH,
    "r2_translation": R2_TRANSLATION,
    "r2_personal": R2_PERSONAL,
    "r2_corrections": R2_CORRECTIONS,
    "r2_notes_reminders": R2_NOTES_REMINDERS,
    "r2_lists_kali": R2_LISTS_KALI,
    "r2_followups": R2_FOLLOWUPS,
    "r2_search": R2_SEARCH,
    "r2_mixed_script": R2_MIXED_SCRIPT,
}

API_PHRASES = [
    ("mata hithena deyak kiyanna", ["API uththare"]),
    ("Dubai wala job ekak hoyanne kohomada", ["API uththare"]),
    ("mage girlfriend ta wish ekak liyala denna", ["API uththare"]),
    ("heta mata mokada karanna one", ["API uththare"]),
    ("mata gym plan ekak document ekak widiyata hadala denna",
     ["haduwa"]),
    ("documents balanna", ["Gym Plan"]),
    ("Mythical Heart ekata post ekak draft karala denna", ["haduwa"]),
    ("actions balanna", ["pending"]),
    ("action 1 allow karanna", ["approve", "publish/send kale na"]),
    ("action 1 epa", ["approve"], []),  # decided: cannot reject now
]


def _fake_weather(city=None, tomorrow=False):
    place = (city or "Dubai").strip().title()
    if tomorrow:
        return ({
            "city": place, "country": "", "day": "tomorrow",
            "temperature_c": 34, "feels_like_c": 36,
            "humidity_percent": None, "wind_kmh": 14,
            "condition": "clear sky", "high_c": 34, "low_c": 26,
            "rain_chance_percent": 20, "source": "Open-Meteo",
        }, "")
    return ({
        "city": place, "country": "", "day": "today",
        "temperature_c": 31,
        "feels_like_c": 33, "humidity_percent": 40, "wind_kmh": 10,
        "condition": "ahasa pahadili", "high_c": 35, "low_c": 27,
        "rain_chance_percent": 5, "source": "Open-Meteo",
    }, "")


class _ScenarioBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="jarvis-scenario-")
        env = mock.patch.dict(os.environ, {
            "JARVIS_DATA_DIR": self.tmp,
            "JARVIS_SEARCH": "on",
        })
        env.start()
        self.addCleanup(env.stop)
        for key in ("JARVIS_MODEL", "JARVIS_API_KEY", "DATABASE_URL"):
            os.environ.pop(key, None)
        model._cache.clear()
        self.addCleanup(model._cache.clear)
        patches = [
            mock.patch.object(weather, "get_weather_detailed",
                              side_effect=_fake_weather),
            mock.patch.object(
                search, "search",
                return_value={"answer": "Mock answer.",
                              "source": "Wikipedia",
                              "link": "https://example.com"}),
            mock.patch.object(commands, "is_online",
                              return_value=True),
            mock.patch.object(commands.wifi, "status",
                              return_value="mock wifi"),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def run_conversation(self, steps):
        for phrase, contains, *rest in steps:
            not_contains = rest[0] if rest else []
            with self.subTest(phrase=phrase):
                reply = respond(phrase)
                self.assertIsInstance(reply, str)
                self.assertTrue(reply.strip(),
                                "empty reply for %r" % phrase)
                for needle in contains:
                    self.assertIn(
                        needle.lower(), reply.lower(),
                        "%r -> %r (missing %r)" % (phrase, reply, needle))
                for needle in not_contains:
                    self.assertNotIn(
                        needle.lower(), reply.lower(),
                        "%r -> %r (should not contain %r)"
                        % (phrase, reply, needle))


class TestConversations(_ScenarioBase):
    def test_greetings(self):
        self.run_conversation(GREETINGS)

    def test_time_date(self):
        self.run_conversation(TIME_DATE)

    def test_weather(self):
        self.run_conversation(WEATHER)

    def test_memory(self):
        self.run_conversation(MEMORY)

    def test_math_system(self):
        self.run_conversation(MATH_SYSTEM)

    def test_search(self):
        self.run_conversation(SEARCH)

    def test_empty_lists_and_kali(self):
        self.run_conversation(EMPTY_LISTS)

    def test_history(self):
        self.run_conversation(HISTORY)

    def test_r2_mixed_long(self):
        self.run_conversation(R2_MIXED_LONG)

    def test_r2_weather(self):
        self.run_conversation(R2_WEATHER)

    def test_r2_math(self):
        self.run_conversation(R2_MATH)

    def test_r2_translation(self):
        self.run_conversation(R2_TRANSLATION)

    def test_r2_personal(self):
        self.run_conversation(R2_PERSONAL)

    def test_r2_corrections(self):
        self.run_conversation(R2_CORRECTIONS)

    def test_r2_notes_reminders(self):
        self.run_conversation(R2_NOTES_REMINDERS)

    def test_r2_lists_kali(self):
        self.run_conversation(R2_LISTS_KALI)

    def test_r2_followups(self):
        self.run_conversation(R2_FOLLOWUPS)

    def test_r2_search(self):
        self.run_conversation(R2_SEARCH)

    def test_r2_mixed_script(self):
        self.run_conversation(R2_MIXED_SCRIPT)


class TestSeededFlows(_ScenarioBase):
    """Documents/actions/proposals/kali with real seeded items."""

    def test_document_flow(self):
        documents.create_document("Gym Plan", "Day1 chest")
        self.run_conversation([
            ("documents balanna", ["Gym Plan"], []),
            ("document 1 balanna", ["Day1 chest"], []),
            ("document 1", ["Day1 chest"], []),
            ("document 9 balanna", ["document ekak na"], []),
        ])

    def test_action_flow(self):
        actions.create_action("facebook_post", "Post",
                              "Caption here", "Mythical Heart")
        self.run_conversation([
            ("actions balanna", ["pending"], []),
            ("action 1 balanna", ["Caption here"], []),
            ("action 1 allow karanna",
             ["approve", "publish/send kale na"], []),
            ("action 1 balanna", ["ready"], []),
            ("action 1 epa", ["approve"], []),
        ])

    def test_proposal_flow(self):
        proposals.create_proposal(
            "WiFi tool", "wifi balanna",
            [{"path": "core/wifi.py", "content": "# wifi\n"}], request="wifi tool eka hadanna")
        self.run_conversation([
            ("proposals balanna", ["WiFi tool", "pending"], []),
            ("proposal 1 balanna", ["WiFi tool"], []),
            ("ko thama nadda", ["approval"], []),
            ("proposal 1 epa", ["reject"], []),
            ("proposals balanna", ["rejected"], []),
        ])

    def test_r2_seeded_variations(self):
        documents.create_document("Shopping List", "eggs, milk")
        actions.create_action("message", "Wish", "Suba upandinayak",
                              "amma")
        proposals.create_proposal(
            "Calculator", "ganan hadanna",
            [{"path": "core/calc.py", "content": "# calc\n"}],
            request="calculator tool ekak hadanna")
        kali.create_job("dns_lookup", "example.com",
                        request="example.com dns balanna")
        self.run_conversation([
            ("mage documents monawada", ["Shopping List"], []),
            ("document 1 penwanna", ["eggs, milk"], []),
            ("mage actions monawada", ["Wish"], []),
            ("action 1 penwanna", ["Suba upandinayak"], []),
            ("mage proposals monawada", ["Calculator"], []),
            ("proposal 1 penwanna", ["Calculator"], []),
            ("kali jobs penwanna", ["dns_lookup"], []),
            ("kali job 1 allow karanna", ["approve"], []),
            ("action 1 allow karanna",
             ["approve", "publish/send kale na"], []),
            ("proposal 1 epa", ["reject"], []),
            ("documents penwanna", ["Shopping List"], []),
            ("actions penwanna", ["Wish"], []),
        ])

    def test_kali_flow(self):
        kali.create_job("ping", "google.com",
                        request="google.com ping karanna")
        self.run_conversation([
            ("kali jobs balanna", ["ping", "google.com"], []),
            ("kali job 1 epa", ["reject"], []),
            ("kali jobs balanna", ["reject"], []),
        ])


class _FakeApiResponse:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self._body


class TestApiBrainScenarios(_ScenarioBase):
    """Normal conversation + tool calls through a mocked API."""

    def _fake_api(self, request, timeout=None):
        body = json.loads(request.data)
        messages = body.get("messages", [])
        if any(m.get("role") == "tool" for m in messages):
            return _FakeApiResponse({"choices": [{"message": {
                "content": "Hari, eka haduwa. Card eka balanna."}}]})
        last_user = ""
        for message in reversed(messages):
            if message.get("role") == "user":
                last_user = str(message.get("content", "")).lower()
                break
        tool = None
        if "document" in last_user:
            tool = ("create_document",
                    {"title": "Gym Plan", "content": "Day1 chest"})
        elif "draft" in last_user:
            tool = ("draft_action",
                    {"kind": "facebook_post", "title": "Post",
                     "content": "Caption", "target": "Mythical Heart"})
        if tool:
            return _FakeApiResponse({"choices": [{"message": {
                "content": "",
                "tool_calls": [{
                    "id": "call-1", "type": "function",
                    "function": {"name": tool[0],
                                 "arguments": json.dumps(tool[1])},
                }],
            }}]})
        return _FakeApiResponse({"choices": [{"message": {
            "content": "API uththare: hari Dulanjan."}}]})

    def test_api_conversation_and_tools(self):
        os.environ["JARVIS_MODEL"] = "api"
        os.environ["JARVIS_API_KEY"] = "test-key-not-real"
        model._cache.clear()
        with mock.patch("core.models.api.urllib.request.urlopen",
                        side_effect=self._fake_api):
            self.run_conversation(
                [(p, c, []) for p, c, *r in API_PHRASES])


class TestInterfaceBugRound(_ScenarioBase):
    """Exact phrases from the 2026-12-26 late interface test."""

    def test_late_greetings_and_bye_singlish(self):
        late = clock.now().replace(hour=22, minute=40)
        with mock.patch.object(clock, "now", return_value=late):
            self.run_conversation([
                ("suba rathriyak", ["Suba rathriyak"],
                 ["Suba sandawak"]),
                ("ayubowan", ["Suba rathriyak", "JARVIS"],
                 ["Suba sandawak"]),
                ("bye", ["Parissamin inna", "Ayeth hamuwemu"],
                 ["Take care"]),
            ])

    def test_galle_weather_singlish_name_and_condition(self):
        self.run_conversation([
            ("Galle weather eka kohomada",
             ["Ada Galle wala weather eka", "ahasa pahadili"],
             ["clear sky", "Weather in"]),
            ("Galle wala weather eka kohomada", ["Galle"], []),
        ])

    def test_document_literal_escapes_unescaped(self):
        doc = documents.create_document(
            "Gym Plan", r"Day 1\n\nChest\nDay 2\tLegs")
        self.assertEqual(doc["content"],
                         "Day 1\n\nChest\nDay 2\tLegs")
        self.run_conversation([
            ("document 1 balanna", ["Day 1\n\nChest"],
             [r"\n\n"]),
        ])

    def test_action_and_proposal_view_wording(self):
        actions.create_action("facebook_post", "Post",
                              "Caption here", "Mythical Heart")
        prop = proposals.create_proposal(
            "WiFi tool", "wifi balanna",
            [{"path": "core/wifi.py", "content": "# wifi\n"}],
            request="wifi tool eka hadanna")
        proposals._update(prop["id"], status="applied",
                          commit_sha="abcdef123456")
        self.run_conversation([
            ("action 1 balanna",
             ["[pending_approval]", "Caption here",
              "publish/send wela na"], ["haduwa"]),
            ("proposal 1 balanna",
             ["[applied]", "apply wela iwarai", "abcdef1"],
             ["allow karanna", "Approve", "haduwa"]),
            ("proposals balanna", ["[applied]"],
             ["allow karanna"]),
        ])

    def test_kali_job_target_consistency(self):
        job = kali.create_job("ping", "google.com",
                              request="google.com ping karanna")
        again = kali.create_job("ping", "GOOGLE.COM",
                                request="google.com ping karanna")
        self.assertEqual(again["id"], job["id"])  # no duplicate
        self.assertEqual(len(kali.all_jobs()), 1)
        # Stored target not in validated form: never approved/run.
        kali._update(job["id"], target="GOOGLE.COM")
        reply = respond("kali job 1 allow karanna")
        self.assertIn("fail", reply)
        self.assertEqual(kali.get_job(job["id"])["status"],
                         "rejected")
        self.assertIsNone(kali.poll_job())


class TestInterfaceBugRound2(_ScenarioBase):
    """Exact phrases from the next interface-test round."""

    def test_language_switch_sinhala_english_singlish(self):
        self.run_conversation([
            ("Sinhala walin kiyanna", ["සිංහලෙන්"], ["theruma"]),
            ("welawa kiyada", ["දැන් වෙලාව", "ඩුබායි"], []),
            ("English walin kiyanna", ["reply in English"],
             ["theruma"]),
            ("welawa kiyada", ["The time is", "Dubai"], []),
            ("Singlish walin kiyanna", ["Singlish walin"], []),
            ("welawa kiyada", ["Dan welawa", "Dubai"], []),
            # A phrase to translate is not a language switch.
            ("ayubowan english walin kiyanna", ["hello"], []),
            ("welawa kiyada", ["Dan welawa"], []),
        ])

    def test_kamathima_kama_recall_variants(self):
        self.run_conversation([
            ("mage kamathima kama pizza mathaka thiyanna",
             ["kamathima kama", "pizza"], []),
            ("mage kamathima kama monawada", ["pizza"], []),
            ("kamathima kama mokakda", ["pizza"], []),
            ("mage kamathima kema mokakda", ["pizza"], []),
            ("eka waradi, mage kamathima kama burger",
             ["hadagaththa", "burger"], []),
            ("mage kamathima kama mokakda", ["burger"],
             ["pizza"]),
        ])
        # Stored under the real multi-word key, not kamathima=
        # "kama burger".
        self.assertEqual(memory.all_facts().get("kamathima kama"),
                         "burger")
        self.assertNotIn("kamathima", memory.all_facts())

    def _seed_raw_facts(self, facts):
        # Seed exactly as an old/brain-tool save left it in the
        # permanent memory document (bypassing canonicalisation).
        data = memory._load()
        data["facts"] = dict(facts)
        memory._save(data)

    def test_kamathima_kama_legacy_brain_tool_keys(self):
        # Live: "mathaka thiyanna mage kamathima kama kottu"
        # went to the brain tool, which may store any of these
        # key/value forms; local recall must recover all.
        legacy = [
            ("mage kamathima kama", "kottu"),
            ("oyage kamathima kama eka", "kottu"),
            ("favorite food", "kottu"),
            ("favorite_food", "kottu"),
            ("kamathima kema", "kottu"),
            ("kamathima", "kottu"),
            ("kamathima", "kama kottu"),
            ("kama", "kottu"),
            ("food", "kottu"),
            ("dulanjan kamathima kama",
             "oyage kamathima kama kottu"),
        ]
        for key, value in legacy:
            with self.subTest(key=key, value=value):
                self._seed_raw_facts({key: value})
                reply = respond("mage kamathima kama mokakda")
                self.assertIn("kottu", reply.lower())
                self.assertNotIn("danne na", reply.lower())

    def test_kamathima_kama_brain_tool_save_canonical(self):
        for key in ("favorite food", "mage kamathima kama",
                    "kamathima_kama", "oyage kamathima kema eka"):
            with self.subTest(key=key):
                self._seed_raw_facts({})
                result = tools._remember_fact(
                    {"key": key, "value": "kottu"}, "singlish")
                self.assertEqual(result["key"], "kamathima kama")
                self.assertEqual(
                    memory.all_facts(),
                    {"kamathima kama": "kottu"})
                self.assertIn(
                    "kottu",
                    respond("mage kamathima kama mokakda").lower())

    def test_kamathima_kama_reversed_remember_and_correction(self):
        self._seed_raw_facts({"favorite food": "pizza"})
        self.run_conversation([
            ("mathaka thiyanna mage kamathima kama kottu",
             ["kamathima kama", "kottu"], []),
            ("mage kamathima kama mokakda", ["kottu"],
             ["pizza", "danne na"]),
        ])
        # Legacy alias key is gone, only the canonical fact.
        self.assertEqual(memory.all_facts(),
                         {"kamathima kama": "kottu"})

    def _seed_raw_memory(self, **stores):
        data = memory._load()
        data["facts"] = {}
        for key, value in stores.items():
            data[key] = value
        memory._save(data)

    def test_kamathima_kama_recovered_from_learned(self):
        # Live: facts empty, "kottu" only in a taught entry
        # whose question form find_learned cannot match.
        learned_forms = [
            [{"q": "mathaka thiyanna mage kamathima kama kottu",
              "a": "Hari, mathaka thiyagaththa."}],
            [{"q": "mage kamathima kama mokakda",
              "a": "Oyage kamathima kama kottu."}],
            [{"q": "mage kamathima kama mokakda", "a": "kottu"}],
            [{"q": "kamathima kama", "a": "chicken kottu"}],
        ]
        for learned in learned_forms:
            with self.subTest(learned=learned):
                self._seed_raw_memory(learned=learned, history=[],
                                      notes=[])
                reply = respond("mage kamathima kama mokakda")
                self.assertIn("kottu", reply.lower())
                self.assertNotIn("danne na", reply.lower())
                # Still answered on a second ask (promoted to
                # a fact, or via the taught answer itself).
                self.assertIn("kottu", respond(
                    "mage kamathima kama mokakda").lower())

    def test_kamathima_kama_recovered_from_history(self):
        history_forms = [
            [{"user": "mathaka thiyanna mage kamathima kama "
                      "kottu",
              "jarvis": "Hari Dulanjan, mama eka mathaka "
                        "thiyagaththa: oyage kamathima kama "
                        "kottu."}],
            [{"user": "mage kamathima kama chicken kottu, "
                      "mathaka thiyanna",
              "jarvis": "Hari, mathaka thiyagaththa."}],
            # Newest mention wins over an older one.
            [{"user": "mage kamathima kama pizza mathaka "
                      "thiyanna", "jarvis": "Hari."},
             {"user": "eka waradi, mage kamathima kama burger",
              "jarvis": "Hari, hadagaththa."}],
        ]
        expected = ["kottu", "chicken kottu", "burger"]
        for history, want in zip(history_forms, expected):
            with self.subTest(history=history):
                self._seed_raw_memory(history=history, learned=[],
                                      notes=[])
                reply = respond("mage kamathima kama mokakda")
                self.assertIn(want, reply.lower())
                self.assertNotIn("danne na", reply.lower())
        self.assertNotIn(
            "pizza", respond(
                "mage kamathima kama mokakda").lower())

    def test_kamathima_kama_recovered_from_notes(self):
        self._seed_raw_memory(
            notes=["Dulanjan kamathima kama: kottu"],
            learned=[], history=[])
        reply = respond("mage kamathima kama mokakda")
        self.assertIn("kottu", reply.lower())
        self.assertNotIn("danne na", reply.lower())

    def test_kamathima_kama_question_history_no_false_recall(self):
        # Only the question itself (and a "danne na") in
        # history: still honestly unknown, no invented food.
        self._seed_raw_memory(
            history=[{"user": "mage kamathima kama mokakda",
                      "jarvis": "Oyage kamathima kama mama thama "
                                "danne na."}],
            learned=[], notes=[])
        reply = respond("mage kamathima kama mokakda")
        self.assertIn("danne na", reply.lower())
        self.assertEqual(memory.all_facts(), {})

    def test_kamathima_kama_forget_not_resurrected(self):
        self._seed_raw_memory(
            history=[{"user": "mathaka thiyanna mage kamathima "
                              "kama kottu",
                      "jarvis": "Hari, mathaka thiyagaththa."}],
            learned=[], notes=[])
        self.assertIn("kottu", respond(
            "mage kamathima kama mokakda").lower())
        respond("mage kamathima kama amathaka karanna")
        reply = respond("mage kamathima kama mokakda")
        self.assertIn("danne na", reply.lower())
        self.assertNotIn("kottu", reply.lower())

    def test_kamathima_paata_not_hijacked_by_kama(self):
        self._seed_raw_facts({
            "favorite food": "kottu",
            "kamathima paata": "nil paata",
        })
        self.run_conversation([
            ("mage kamathima kama mokakda", ["kottu"],
             ["nil"]),
            ("mage kamathima paata mokakda", ["nil paata"],
             ["kottu"]),
        ])

    def test_api_removed_memory_stays(self):
        self.run_conversation([
            ("API eka ain kaloth oyage memory eka nathi wenawada",
             ["nathi wenne na", "permanent memory",
              "mula idan patan ganna one na"], ["therenne na"]),
            ("free API eka ain kaloth kalin katha mathaka "
             "thiyenawada", ["nathi wenne na", "history"], []),
        ])

    def test_search_sri_lanka_relevance(self):
        self.assertEqual(
            search.clean_query("Sri Lanka gana hoyanna"),
            "Sri Lanka")
        self.assertEqual(
            search.clean_query("Sri Lanka gana wisthara hoyanna"),
            "Sri Lanka")
        self.assertFalse(search.is_relevant(
            "Sri Lanka", {"answer": "Paris is the capital "
                                    "of France."}))
        self.assertTrue(search.is_relevant(
            "capital of Sri Lanka",
            {"answer": "Sri Jayawardenepura Kotte is the "
                       "capital of Sri Lanka."}))
        # Irrelevant first hit is skipped, relevant one wins.
        def fake_fetch(url):
            if "duckduckgo" in url:
                return {"RelatedTopics": [
                    {"Text": "Paris is the capital of France.",
                     "FirstURL": "https://example.com/paris"},
                    {"Text": "Sri Lanka is an island country.",
                     "FirstURL": "https://example.com/sri-lanka"},
                ]}
            return {}
        with mock.patch.object(search, "_fetch_json",
                               side_effect=fake_fetch):
            # _ScenarioBase mocks search.search itself; call the
            # DuckDuckGo layer directly for the relevance check.
            result = search._duckduckgo("Sri Lanka")
        self.assertIn("Sri Lanka is an island", result["answer"])
        self.run_conversation([
            ("Sri Lanka gana hoyanna", ["Mock answer"], []),
        ])

    def test_reminder_no_subject_asks_then_saves(self):
        self.run_conversation([
            ("mata reminder ekak danna",
             ["mokakda mathak karanna one"], ["reminder eka damma"]),
            ("heta gym yanna", ["reminder eka damma",
                               "heta gym yanna"], []),
            ("mata heta mathak karanna",
             ["mokakda mathak karanna one", "heta"], []),
            ("amma ta call karanna",
             ["heta amma ta call karanna"], []),
            ("reminders balanna", ["heta gym yanna",
                                   "amma ta call"], []),
        ])
        self.assertEqual(len(memory.all_reminders()), 2)

    def test_spelling_consistency_prompt(self):
        prompt = commands.language.system_prompt("singlish")
        self.assertIn("SPELLING RULE", prompt)
        self.assertIn("wisthara (never visthara)", prompt)
        self.assertIn("mathaka", prompt)
        self.assertIn("MEMORY/API RULE", prompt)
        self.assertIn("NOT erased", prompt)



class TestInterfaceBugRound3(_ScenarioBase):
    """2026-12-26 late interface round: ada wada, tool-name
    leak, heta weather forecast, president search, spelling."""

    def test_ada_wada_is_today_not_tomorrow(self):
        self.run_conversation([
            ("mage gym time eka heta 6ta mathaka thiyanna",
             ["heta 6ta"], []),
            ("ada wada monawada",
             ["Ada wada kiyala mukuth save karala na",
              "Heta dewal thiyenawa, ewa ada newei",
              "gym time: heta 6ta"], []),
            ("heta wada monawada",
             ["Heta wada:", "gym time: heta 6ta"],
             ["Ada wada kiyala"]),
            ("ada plan eka",
             ["Ada wada kiyala mukuth"], []),
            ("mathak karanna ada 8ta wada yanna",
             ["reminder eka damma"], []),
            ("ada wada monawada",
             ["Ada wada:", "ada 8ta wada yanna"], []),
        ])

    def test_no_internal_tool_names_in_reply(self):
        from core import language
        reply = language.clean_reply(
            "search_internet tool eken hoyala, get_weather "
            "eken balala, remember_fact eken mathaka "
            "thiyagaththa. visthara nethnam oone behe.",
            "singlish")
        for name in tools.TOOL_NAMES:
            self.assertNotIn(name, reply)
        self.assertIn("internet search", reply)
        self.assertIn("wisthara nathnam one ba", reply)
        prompt = language.system_prompt("singlish")
        self.assertIn("NO INTERNAL NAMES RULE", prompt)
        self.assertIn("DAY RULE", prompt)
        self.assertIn("ada = today, heta = tomorrow", prompt)

    def test_heta_weather_is_tomorrow_forecast(self):
        reply = respond("heta weather eka kohomada")
        self.assertIn("Heta Dubai wala weather eka", reply)
        self.assertIn("heta high 34°C, low 26°C", reply)
        self.assertIn("wassa chance eka 20%", reply)
        self.assertNotIn("thama balanna ba", reply)
        self.assertNotIn("Ada Dubai", reply)
        # Tool layer passes day through too.
        result = json.loads(tools.execute_tool(
            "get_weather", {"city": "Dubai", "day": "tomorrow"}))
        self.assertEqual(result["day"], "tomorrow")
        self.assertEqual(result["high_c"], 34)

    def test_open_meteo_tomorrow_daily_index(self):
        forecast = {
            "current": {"temperature_2m": 31.0,
                        "relative_humidity_2m": 40,
                        "apparent_temperature": 33.0,
                        "weather_code": 0, "wind_speed_10m": 10.0},
            "daily": {
                "time": ["2026-12-26", "2026-12-27"],
                "weather_code": [0, 61],
                "temperature_2m_max": [35.0, 30.0],
                "temperature_2m_min": [27.0, 25.0],
                "apparent_temperature_max": [37.0, 32.0],
                "apparent_temperature_min": [28.0, 26.0],
                "precipitation_probability_max": [5, 80],
                "wind_speed_10m_max": [12.0, 20.0]}}
        with mock.patch("core.weather._fetch_json",
                        return_value=forecast) as fetch:
            result, _detail = _REAL_WEATHER_DETAILED(
                "Dubai", tomorrow=True)
        self.assertEqual(result["day"], "tomorrow")
        self.assertEqual(result["date"], "2026-12-27")
        self.assertEqual(result["high_c"], 30.0)
        self.assertEqual(result["low_c"], 25.0)
        self.assertEqual(result["condition"], "light rain")
        self.assertEqual(result["rain_chance_percent"], 80)
        self.assertIn("forecast_days=2", fetch.call_args[0][0])
        self.assertIn("daily=", fetch.call_args[0][0])

    def test_president_search_names_current_holder(self):
        self.assertEqual(
            search.clean_query("Sri Lanka janadhipathi kawda"),
            "president of Sri Lanka")
        self.assertEqual(
            search.clean_query(
                "Sri Lankawe janadhipathi kawda"),
            "president of Sri Lanka")
        extract = {
            "query": {"pages": {"1": {"extract":
                "The president of Sri Lanka is the head of "
                "state. The incumbent president is Anura "
                "Kumara Dissanayake, since 23 September 2024."}}}}
        with mock.patch.object(search, "_fetch_json",
                               return_value=extract) as fetch:
            result = _REAL_SEARCH(
                "Sri Lanka janadhipathi kawda", "singlish")
        self.assertIn("Anura Kumara Dissanayake",
                      result["answer"])
        self.assertIn("titles=President+of+Sri+Lanka",
                      fetch.call_args[0][0])
        # Chat phrase routes to search (mocked in base class).
        self.run_conversation([
            ("Sri Lanka janadhipathi kawda", ["Mock answer"], []),
        ])

    def test_spelling_prompt_expanded(self):
        prompt = commands.language.system_prompt("singlish")
        for needle in ("nathnam (never nethnam)",
                       "one (never oone)", "ba (never behe)",
                       "Singlish (never Sinhlish)",
                       "janadhipathi", "aganuwara",
                       "never $...$ markup"):
            self.assertIn(needle, prompt)


class TestInterfaceBugRound4(_ScenarioBase):
    """Caption contradiction, emotion, recall dump (2026-12-27)."""

    def test_caption_action_created_then_api_error(self):
        os.environ.update({
            "JARVIS_MODEL": "api", "JARVIS_API_KEY": "fake-key",
            "JARVIS_API_BASE":
                "https://generativelanguage.googleapis.com/v1beta/openai/",
            "JARVIS_API_MODEL": "gemini-3.5-flash-lite"})
        model._cache.clear()
        calls = []

        class Resp:
            def __enter__(self):
                return self
            def __exit__(self, *exc):
                return False
            def read(self):
                return json.dumps({"choices": [{"message": {
                    "role": "assistant", "content": None,
                    "tool_calls": [{
                        "id": "c1", "type": "function",
                        "function": {
                            "name": "draft_action",
                            "arguments": json.dumps({
                                "kind": "facebook_post",
                                "title": "Caption",
                                "content": "Hitha touch karana caption ekak",
                                "target": "Mythical Heart"})}}]}}]}
                    ).encode()

        def fake_urlopen(request, timeout=None):
            calls.append(1)
            if len(calls) == 1:
                return Resp()
            raise urllib.error.HTTPError(
                request.full_url, 500, "err", None, None)

        with mock.patch("core.models.api.urllib.request.urlopen",
                        side_effect=fake_urlopen):
            reply = respond("caption ekak hadanna")
        self.assertIn("Action #1", reply)
        self.assertIn("caption", reply.lower())
        self.assertNotIn("API eken error", reply)
        self.assertNotIn("offline widihata", reply)
        self.assertEqual(len(actions.all_actions()), 1)

    def test_emotion_exact_phrases(self):
        self.run_conversation([
            ("mama sathutui", ["matath sathutui"], ["therenne na"]),
            ("mata sathutui", ["sathutui"], ["therenne na"]),
            ("mama dukai", ["mama innawa"], ["therenne na"]),
            ("mata mahansi", ["rest"], ["therenne na"]),
        ])

    def test_recall_is_compact_not_dump(self):
        for i in range(8):
            memory.add_history("topic number %d gana katha kala" % i,
                               "hari")
        reply = respond("kalin monada kare")
        self.assertIn("mathakai", reply)
        self.assertIn("topic number 7", reply)
        self.assertNotIn("topic number 0", reply)
        self.assertNotIn("topic number 4", reply)
        self.assertNotIn("Sampurnayenma balanna", reply)
        self.assertLessEqual(len(reply.splitlines()), 5)
        self.assertLess(len(reply), 500)


class TestScenarioCount(unittest.TestCase):
    def test_at_least_100_scenarios(self):
        total = sum(len(steps) for steps in CONVERSATIONS.values())
        total += len(API_PHRASES) + 4 + 5 + 5 + 3 + 12  # seeded
        self.assertGreaterEqual(total, 250)


if __name__ == "__main__":
    unittest.main()

class TestProposal3SimHonest(_ScenarioBase):
    def test_sim_honest_and_followups(self):
        from core import proposals
        prop = proposals.create_proposal("Sim eka haraha phone eka hoyana feature eka", "sim", [{"path":"core/sim_tracker.py","content":"# sim\n"}], request="sim eka haraha phone hoyanna")
        proposals._update(prop["id"], status="applied", commit_sha="f9561fb5785")
        for phrase in ["Proposal #3 mokada une?",
                       "Eka danatamath karala thiyenne. Eth ai wada karanne naththe?",
                       "Ko ithin mata kisima features ekak add una kiyala update ekak dunne nane?"]:
            reply = respond(phrase)
            self.assertIn("apply wela iwarai", reply, phrase)
            self.assertNotIn("pending thiyenawa", reply)
        reply = respond("sim eka haraha phone eka hoyanna")
        self.assertIn("mata ba", reply)
        self.assertNotIn("Tower", reply)
        self.assertNotIn("dBm", reply)

    def test_why_not_write_code_for_sim(self):
        # IMG_2283 exact phrase: fell to the API brain, errored,
        # and he got the API-error/teach fallback. Must be a
        # local honest operator-access explanation.
        reply = respond(
            "Ithin eka nisa thama mama oyata kiuwe ehema karanna "
            "puluwan code ekak hadanna kiyala. Ai oya ehema "
            "karanne naththe?")
        self.assertIn("operator", reply)
        self.assertIn("permission", reply)
        self.assertIn("boru location", reply)
        self.assertIn("Find My", reply)
        self.assertNotIn("API eken error", reply)
        self.assertNotIn("offline widihata", reply)
        self.assertNotIn("therenne na", reply)
        self.assertNotIn("pending", reply)


class TestDeployStatusAndSelfTest(_ScenarioBase):
    """IMG_2284: deploy-proof question + invented test phrase."""

    def test_deploy_question_answered_locally(self):
        reply = respond(
            "Deploy unama hari kiyala mama danaganne kohomada?")
        self.assertIn("live", reply)
        self.assertIn("JARVIS v", reply)
        self.assertIn("mage ekak test karanna", reply)
        self.assertNotIn("API eken error", reply)
        self.assertNotIn("offline widihata", reply)
        self.assertNotIn("therenne na", reply)

    def test_mage_ekak_test_karanna_runs_self_test(self):
        reply = respond("Mage ekak test karanna.")
        self.assertIn("test kala", reply)
        self.assertIn("online", reply)
        self.assertIn("Version eka: JARVIS v", reply)
        self.assertIn("Dubai", reply)
        self.assertNotIn("API eken error", reply)
        self.assertNotIn("offline widihata", reply)
        self.assertNotIn("therenne na", reply)

    def test_self_test_does_not_hijack_other_tests(self):
        self.assertFalse(
            commands._is_self_test_request("photo ekak test karanna"))
        self.assertFalse(
            commands._is_self_test_request("wifi test karanna"))
        self.assertTrue(
            commands._is_deploy_status_request("deploy eka hari da"))


class TestInterfaceBugRound5(_ScenarioBase):
    """oyata mathakada / help offline / photo read-vs-generate /
    Kali timestamp (interface testing, 2026-12-27)."""

    def test_oyata_mathakada(self):
        for phrase in ("oyata mathakada", "oyata mathakada?",
                       "oyata mama mathakada", "mathakada",
                       "do you remember me"):
            reply = respond(phrase)
            self.assertIn("Dulanjan", reply, phrase)
            self.assertIn("mathakai", reply.lower(), phrase)
            self.assertNotIn("therenne na", reply, phrase)
        reply = respond("ඔයාට මතකද")
        self.assertIn("Dulanjan", reply)
        self.assertIn("මතකයි", reply)

    def test_help_no_offline_overclaim(self):
        for phrase in ("udaw", "help", "උදව්"):
            reply = respond(phrase)
            self.assertIn("internet", reply.lower(), phrase)
            self.assertNotIn("ithiri siyalla internet nathuwath",
                             reply.lower(), phrase)
            self.assertNotIn("everything else works fully offline",
                             reply.lower(), phrase)
            self.assertNotIn("ඉතිරි සියල්ල internet නැතුවත්",
                             reply, phrase)
        reply = respond("oya mokakda karanne")
        self.assertIn("internet one", reply)
        self.assertNotIn("okkoma internet nathuwath", reply.lower())

    def test_photo_read_vs_generate(self):
        for phrase in ("photo generate karanna puluwanda",
                       "image ekak hadanna puluwanda",
                       "photo edit karanna puluwanda",
                       "mata photo ekak hadala denna",
                       "oyata photo ekak hadanna puluwanda"):
            reply = respond(phrase)
            self.assertIn("thama ba", reply.lower(), phrase)
            self.assertIn("kiyawala", reply.lower(), phrase)
            self.assertNotIn("therenne na", reply, phrase)
        for phrase in ("oyata photo kiyawanna puluwanda",
                       "photo ekak balala kiyanna puluwanda",
                       "photo ekak danna puluwanda"):
            reply = respond(phrase)
            self.assertIn("puluwan photo ekak kiyawanna",
                          reply.lower(), phrase)
            self.assertIn("generate karanna thama ba",
                          reply.lower(), phrase)
        # Feature request still goes the proposal route.
        self.assertNotIn("thama ba photo/image",
                         respond("photo tool ekak hadanna").lower())

    def test_kali_timestamp_human(self):
        job = kali.create_job("ping", "google.com",
                              request="ping google.com")
        kali._update(job["id"],
                     created="2026-12-27T02:15:00+04:00")
        data = memory._load()
        data["kali_agent"] = {
            "name": "kali",
            "last_seen": "2026-12-26T22:15:00+00:00"}
        memory._save(data)
        reply = kali.status_text()
        self.assertIn("2026-12-27 02:15 (Dubai)", reply)
        self.assertNotIn("T02:15", reply)
        self.assertNotIn("+04:00", reply)
        self.assertNotIn("+00:00", reply)


class TestRoundLearnedStatusDiagnose(_ScenarioBase):
    """Learned vs facts, status overclaim, diagnose internals,
    wifi raw error, document numbering (2026-12-27)."""

    def test_learned_and_facts_both_listed(self):
        memory.remember("kamathima kama", "kottu")
        respond("igena ganna: mage ballage nama = Bruno")
        for phrase in ("igena gath dewal", "mathaka",
                       "mage mathaka monawada", "facts balanna"):
            reply = respond(phrase)
            self.assertIn("kamathima kama", reply, phrase)
            self.assertIn("kottu", reply, phrase)
            self.assertIn("Bruno", reply, phrase)
            self.assertIn("facts", reply, phrase)
            self.assertIn("igena gath dewal", reply, phrase)

    def test_status_no_overclaim(self):
        for phrase in ("status", "status eka kohomada"):
            reply = respond(phrase)
            self.assertNotIn("Siyaluma commands", reply, phrase)
            self.assertIn("internet one", reply, phrase)
            self.assertIn("fail wenna puluwan", reply, phrase)

    def test_diagnose_no_internals(self):
        from core import health
        text = "\n".join(health.diagnose())
        self.assertIn("Memory: OK", text)
        for bad in ("app.py", "server.py", "core/commands.py",
                    "JARVIS_SEARCH", "JARVIS_API_KEY",
                    "GitHub token", "Errno", "nmcli",
                    "hardcoded"):
            self.assertNotIn(bad, text)

    def test_wifi_no_raw_error(self):
        from core import wifi
        with mock.patch("core.wifi.subprocess.run",
                        side_effect=FileNotFoundError(
                            2, "No such file", "nmcli")):
            self.assertNotIn("Errno", wifi.status())
            self.assertNotIn("nmcli", wifi.status())
            reply = respond("wifi")
        self.assertIn("WiFi", reply)
        self.assertIn("server", reply)
        self.assertNotIn("Errno", reply)
        self.assertNotIn("nmcli", reply)

    def test_document_numbering(self):
        for i in range(1, 5):
            documents.create_document("Doc %d" % i, "content %d" % i)
        reply = respond("documents balanna")
        for i in range(1, 5):
            self.assertIn("#%d Doc %d" % (i, i), reply)
        self.assertIn("cards walin ankaya", reply)
        html = (Path(__file__).resolve().parent.parent
                / "web" / "index.html").read_text()
        self.assertIn("slice(-3)", html)  # latest 3, in order
        self.assertIn("'⬇️ #' + d.id", html)  # numbered buttons


class TestKeywordHijackEveryday(_ScenarioBase):
    """kalin/udaw/heta in everyday phrases must not hijack
    recall/help/weather; song/price must not teach-fallback
    when the API brain is down (2026-12-27)."""

    def test_kalin_everyday_not_recall_dump(self):
        respond("welawa kiyada")  # seed history
        reply = respond(
            "kalin mata udaw karapu kenata sthuthi kiyanna one")
        self.assertIn("bohoma sthuthi", reply.lower())
        self.assertNotIn("Api kalin katha kale", reply)
        reply = respond("kalin monada une kiyala mata mathaka na")
        self.assertIn("kalin monada kare", reply.lower())
        self.assertNotIn("Api kalin katha kale", reply)
        reply = respond(
            "kalin api katha karapu wage caption ekak hadanna")
        self.assertIn("caption", reply.lower())
        self.assertNotIn("Api kalin katha kale", reply)
        self.assertNotIn("therenne na", reply.lower())
        # Genuine recall still works.
        reply = respond("kalin monada kare")
        self.assertIn("mathakai", reply.lower())

    def test_gym_before_food_not_recall_dump(self):
        # Exact interface-test phrase: "kalin" = before the
        # gym, not "what did we do before" (2026-12-27).
        respond("welawa kiyada")  # seed history
        reply = respond("gym yanna kalin monada kanna one")
        self.assertIn("gym yanna kalin", reply.lower())
        self.assertIn("kesel", reply.lower())
        self.assertIn("protein", reply.lower())
        self.assertNotIn("Api kalin katha kale", reply)
        self.assertNotIn("history eke na", reply.lower())
        self.assertNotIn("therenne na", reply.lower())
        for phrase in ("workout ekata kalin monada kanna one",
                       "gym ekata kalin kana dewal monawada"):
            reply = respond(phrase)
            self.assertIn("kesel", reply.lower(), phrase)
            self.assertNotIn("Api kalin katha kale", reply, phrase)
        # Genuine recall still works after it.
        reply = respond("kalin monada kare")
        self.assertIn("mathakai", reply.lower())

    def test_udaw_task_not_help_list(self):
        reply = respond("udaw karala mata sinduwak kiyanna")
        self.assertIn("sinduwak", reply.lower())
        self.assertNotIn("me list eka", reply.lower())
        reply = respond("udaw karanna puluwanda mata poem ekak "
                        "liyanna")
        self.assertIn("kaviyak", reply.lower())
        self.assertNotIn("karanna puluwan dewal", reply.lower())
        reply = respond("mata udaw one heta plan ekak hadanna")
        self.assertIn("heta", reply.lower())
        self.assertNotIn("me list eka", reply.lower())
        reply = respond("mata udaw karannako meke mila balanna")
        self.assertIn("milada", reply.lower())
        self.assertNotIn("me list eka", reply.lower())
        # Bare help still lists commands.
        self.assertIn("welawa", respond("udaw").lower())
        self.assertIn("karanna puluwan dewal",
                      respond("mata udaw karanna puluwanda").lower())

    def test_heta_everyday_not_weather_or_fallback(self):
        for phrase in ("heta mata wada thiyenawa",
                       "heta mama gedara yanawa",
                       "heta mata salli one"):
            reply = respond(phrase)
            self.assertIn("heta", reply.lower(), phrase)
            self.assertNotIn("therenne na", reply.lower(), phrase)
            self.assertNotIn("weather", reply.lower(), phrase)
        reply = respond("heta weather nemei, heta plan eka kiyanna")
        self.assertIn("heta wada", reply.lower())
        self.assertNotIn("°c", reply.lower())
        reply = respond("heta udeta mata call karanna")
        self.assertIn("call karanna ba", reply.lower())
        reply = respond("kalin wage ada weather kohomada")
        self.assertIn("weather", reply.lower())
        self.assertNotIn("kalin wage weather", reply.lower())

    def test_song_and_price_no_teach_fallback(self):
        for phrase in ("sinduwak kiyanna", "mata sinduwak hadanna",
                       "song ekak kiyanna"):
            reply = respond(phrase)
            self.assertIn("sinduwak", reply.lower(), phrase)
            self.assertNotIn("therenne na", reply.lower(), phrase)
            self.assertNotIn("ugannanna", reply.lower(), phrase)
        reply = respond("meka kiyada")
        self.assertIn("milada", reply.lower())
        self.assertNotIn("therenne na", reply.lower())
        # Named item: searched (mock), source shown, no guess.
        reply = respond("Dubai wala iPhone price eka kiyada")
        self.assertIn("mock answer", reply.lower())
        self.assertNotIn("therenne na", reply.lower())
        reply = respond("phone ekaka mila kiyada")
        self.assertIn("mock answer", reply.lower())


class TestBatchEverydayRequests(_ScenarioBase):
    """Recipe/exercise/WiFi-password/birthday batch (2026-12-27):
    ordinary requests must not teach-fallback when API is down."""

    def test_recipe_exercise_birthday(self):
        for phrase in ("recipe ekak", "mata recipe ekak denna"):
            reply = respond(phrase)
            self.assertIn("recipe", reply.lower(), phrase)
            self.assertIn("biththara", reply.lower(), phrase)
            self.assertNotIn("therenne na", reply.lower(), phrase)
        for phrase in ("exercise plan",
                       "mata exercise plan ekak hadanna"):
            reply = respond(phrase)
            self.assertIn("exercise plan", reply.lower(), phrase)
            self.assertIn("push-ups", reply.lower(), phrase)
            self.assertNotIn("therenne na", reply.lower(), phrase)
            self.assertNotIn("don't understand", reply.lower(), phrase)
        for phrase in ("mata birthday wish ekak",
                       "birthday wish ekak hadanna"):
            reply = respond(phrase)
            self.assertIn("birthday wish", reply.lower(), phrase)
            self.assertIn("Suba upandinayak", reply, phrase)
            self.assertNotIn("therenne na", reply.lower(), phrase)

    def test_wifi_password_honest_no_guess(self):
        for phrase in ("wifi password",
                       "wifi password eka mokakda"):
            reply = respond(phrase)
            self.assertIn("password", reply.lower(), phrase)
            self.assertTrue(
                "danne na" in reply.lower()
                or "don't know" in reply.lower(), phrase)
            self.assertIn("router", reply.lower(), phrase)
            self.assertNotIn("therenne na", reply.lower(), phrase)
            self.assertNotIn("don't understand", reply.lower(), phrase)


class TestJobInterviewVisaBatch(_ScenarioBase):
    """Job/interview/visa batch (2026-12-27): "mata job ekak
    hoyanna" was hijacked by the "... hoyanna" search suffix;
    interview/visa asks teach-fell-back when the API was down.
    Local help answers instead; the API brain still wins when
    it is up (see API_PHRASES), and Kali jobs / fact recall /
    explicit search are not hijacked."""

    def test_job_search_not_search_hijack(self):
        for phrase in ("mata job ekak hoyanna udaw karanna",
                       "Dubai wala job ekak hoyanne kohomada",
                       "mata aluth job ekak one"):
            reply = respond(phrase)
            self.assertIn("CV", reply, phrase)
            self.assertIn("salli gewanna epa", reply.lower(),
                          phrase)
            self.assertNotIn("mock answer", reply.lower(), phrase)
            self.assertNotIn("kali agent", reply.lower(), phrase)
            self.assertNotIn("kali job", reply.lower(), phrase)
            self.assertNotIn("therenne na", reply.lower(), phrase)
        reply = respond("රැකියාවක් හොයන්නේ කොහොමද")
        self.assertIn("CV", reply)
        self.assertNotIn("therenne na", reply.lower())

    def test_interview_tips(self):
        for phrase in ("mata interview ekakata tips denna",
                       "job interview tips denna",
                       "interview ekata lasthi wenne kohomada"):
            reply = respond(phrase)
            self.assertIn("Interview tips", reply, phrase)
            self.assertIn("practice", reply.lower(), phrase)
            self.assertIn("CV", reply, phrase)
            self.assertNotIn("therenne na", reply.lower(), phrase)
        reply = respond("interview tips")
        self.assertIn("Interview tips", reply)
        self.assertNotIn("don't understand", reply.lower())

    def test_visa_gana(self):
        for phrase in ("visa gana kiyanna",
                       "Dubai visa gana wisthara kiyanna",
                       "mata visa ekak ganna puluwanda"):
            reply = respond(phrase)
            self.assertIn("Visit visa", reply, phrase)
            self.assertIn("official", reply.lower(), phrase)
            self.assertIn("sponsor", reply.lower(), phrase)
            self.assertNotIn("mock answer", reply.lower(), phrase)
            self.assertNotIn("therenne na", reply.lower(), phrase)
        reply = respond("වීසා ගැන කියන්න")
        self.assertIn("Visit visa", reply)
        self.assertIn("නිල", reply)

    def test_guards_not_hijacked(self):
        reply = respond("kali jobs balanna")
        self.assertIn("Kali agent", reply)
        reply = respond("mage job eka mokakda")
        self.assertIn("danne na", reply.lower())
        self.assertNotIn("CV eka update", reply)
        # Explicit search still searches.
        reply = respond("hoyanna: Dubai jobs")
        self.assertIn("Mock answer", reply)


class TestDesignPriceAndDefaultDrafts(_ScenarioBase):
    """Design price + default drafts batch (2026-12-27):
    "design ekaka price eka kiyada" was web-searched as a shop
    product; bare customer/YouTube/Facebook/TikTok draft asks
    teach-fell-back when the API brain was down. Design price
    is Dulanjan's own quote (factors, no invented figure);
    drafts land as pending approval actions, never published.
    """

    def test_design_price_not_search_hijack(self):
        for phrase in ("design ekaka price eka kiyada",
                       "logo design ekaka mila kiyada",
                       "photo frame design price eka kiyada",
                       "poster ekak design karanna kochchara "
                       "charge karannada"):
            reply = respond(phrase)
            self.assertIn("revisions", reply.lower(), phrase)
            self.assertIn("size", reply.lower(), phrase)
            self.assertNotIn("mock answer", reply.lower(), phrase)
            self.assertNotIn("shop ekai model", reply.lower(),
                             phrase)
            self.assertNotIn("therenne na", reply.lower(), phrase)

    def test_customer_default_draft(self):
        for phrase in ("customer kenekta message ekak draft "
                       "karanna",
                       "customer ta reply ekak draft karala denna"):
            reply = respond(phrase)
            self.assertIn("DHK Graphic", reply, phrase)
            self.assertIn("Action #", reply, phrase)
            self.assertIn("publish/send kale na", reply.lower(),
                          phrase)
            self.assertNotIn("therenne na", reply.lower(), phrase)
        pending = [a for a in actions.all_actions()
                   if a["status"] == "pending_approval"
                   and a["target"] == "Customer"]
        # Same default twice reuses one pending card.
        self.assertEqual(len(pending), 1)

    def test_bare_customer_message_exact(self):
        # Exact interface phrase, no verb/topic: ready default
        # draft on a pending card, not a clarifying question
        # or the teach fallback.
        reply = respond("customer message")
        self.assertIn("DHK Graphic", reply)
        self.assertIn("action #", reply.lower())
        self.assertIn("published or sent", reply.lower())
        self.assertNotIn("don't understand", reply.lower())
        self.assertNotIn("therenne na", reply.lower())
        for phrase in ("customer message ekak",
                       "mata customer message ekak one"):
            reply = respond(phrase)
            self.assertIn("DHK Graphic", reply, phrase)
            self.assertIn("Action #", reply, phrase)
            self.assertNotIn("therenne na", reply.lower(), phrase)
        pending = [a for a in actions.all_actions()
                   if a["status"] == "pending_approval"
                   and a["target"] == "Customer"]
        # English + Singlish defaults: one card each, reused
        # on repeat instead of stacking duplicates.
        self.assertEqual(len(pending), 2)
        # Questions/statements about a customer message are
        # not bare asks and must not create a draft.
        reply = respond("customer message eka mokakda?")
        self.assertNotIn("DHK Graphic", reply)
        pending = [a for a in actions.all_actions()
                   if a["status"] == "pending_approval"
                   and a["target"] == "Customer"]
        self.assertEqual(len(pending), 2)

    def test_youtube_default_draft(self):
        for phrase in ("youtube video ekata description ekak "
                       "draft karanna",
                       "youtube title ekak hadanna"):
            reply = respond(phrase)
            self.assertIn("Title options", reply, phrase)
            self.assertIn("Description", reply, phrase)
            self.assertIn("subscribe", reply.lower(), phrase)
            self.assertIn("Action #", reply, phrase)
            self.assertNotIn("therenne na", reply.lower(), phrase)

    def test_facebook_default_draft(self):
        for phrase in ("facebook post ekak draft karanna",
                       "facebook caption ekak hadanna"):
            reply = respond(phrase)
            self.assertIn("#MythicalHeart", reply, phrase)
            self.assertIn("comment", reply.lower(), phrase)
            self.assertIn("Action #", reply, phrase)
            self.assertIn("publish/send kale na", reply.lower(),
                          phrase)
            self.assertNotIn("therenne na", reply.lower(), phrase)
        kinds = [a["kind"] for a in actions.all_actions()]
        self.assertIn("facebook_post", kinds)

    def test_tiktok_default_draft(self):
        for phrase in ("tiktok caption ekak draft karanna",
                       "tiktok video ekata caption ekak hadanna"):
            reply = respond(phrase)
            self.assertIn("#fyp", reply.lower(), phrase)
            self.assertIn("comment", reply.lower(), phrase)
            self.assertIn("Action #", reply, phrase)
            self.assertNotIn("therenne na", reply.lower(), phrase)

    def test_guards_not_hijacked(self):
        # A real product price still searches.
        reply = respond("Dubai wala iPhone price eka kiyada")
        self.assertIn("Mock answer", reply)
        # Explicit search still searches.
        reply = respond("hoyanna: facebook")
        self.assertIn("Mock answer", reply)
        # Generic caption ask still asks the topic (no card).
        reply = respond("caption ekak hadanna")
        self.assertIn("monawa ganada", reply.lower())
