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

from core import (actions, commands, documents, kali, memory,  # noqa: E402
                  model, proposals, search, weather)
from core.engine import respond  # noqa: E402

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
    ("bye", ["Take care"], []),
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
     ["Dubai", "31°C", "clear sky"], []),
    ("ada weather eka kohomada", ["Dubai", "31°C"], []),
    ("Colombo weather eka kohomada", ["Colombo", "31°C"], ["Dubai wala"]),
    ("Colombo wala weather eka kohomada", ["Colombo"], []),
    ("weather eka Colombo wala kohomada", ["Colombo"], []),
    ("weather eka kiyanna", ["31°C"], []),
    ("wassa wadinawada ada", ["weather", "wassa chance"], ["therenne na"]),
    ("heta weather eka kohomada", ["heta", "ada"], []),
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
    ("mage nama mokakda", ["danne na"], []),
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
    ("oyage version eka mokakda", ["v1.3"], ["v1.0"]),
    ("version eka mokakda", ["v1.3"], []),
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

CONVERSATIONS = {
    "greetings": GREETINGS,
    "time_date": TIME_DATE,
    "weather": WEATHER,
    "memory": MEMORY,
    "math_system": MATH_SYSTEM,
    "search": SEARCH,
    "empty_lists": EMPTY_LISTS,
    "history": HISTORY,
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


def _fake_weather(city=None):
    place = (city or "Dubai").strip().title()
    return ({
        "city": place, "country": "", "temperature_c": 31,
        "feels_like_c": 33, "humidity_percent": 40, "wind_kmh": 10,
        "condition": "clear sky", "high_c": 35, "low_c": 27,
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


class TestScenarioCount(unittest.TestCase):
    def test_at_least_100_scenarios(self):
        total = sum(len(steps) for steps in CONVERSATIONS.values())
        total += len(API_PHRASES) + 4 + 5 + 5 + 3  # seeded flows
        self.assertGreaterEqual(total, 100)


if __name__ == "__main__":
    unittest.main()
