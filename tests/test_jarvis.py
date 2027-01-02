"""Tests. Run from the project root:  python -m unittest discover tests

Covers the complete build: Sinhala language lock, modular model
interface with graceful fallbacks, local memory/reminders, corrupt
memory self-repair, voice fallbacks, and server token protection.
No network, no API key and no model download needed.
"""

import hashlib
import hmac
import json
import os
import pathlib
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Isolate memory/history in a temp folder before importing the core.
_TMP = tempfile.mkdtemp(prefix="jarvis-test-")
os.environ["JARVIS_DATA_DIR"] = _TMP
os.environ.pop("JARVIS_MODEL", None)
os.environ.pop("JARVIS_TOKEN", None)
os.environ.pop("JARVIS_API_KEY", None)
# Tests never hit the real internet; search tests mock it.
os.environ["JARVIS_SEARCH"] = "off"

for _wa_key in ("JARVIS_WHATSAPP_VERIFY_TOKEN",
                "JARVIS_WHATSAPP_APP_SECRET",
                "JARVIS_WHATSAPP_ACCESS_TOKEN",
                "JARVIS_WHATSAPP_PHONE_NUMBER_ID",
                "JARVIS_WHATSAPP_ALLOWLIST",
                "JARVIS_WHATSAPP_GRAPH_VERSION"):
    os.environ.pop(_wa_key, None)

from core import (actions, brain, clock, commands, documents,
                  health,
                  kali, language,
                  memory,
                  model, proposals, search, stt, tools, tts,
                  tor_browser, version, weather, whatsapp)  # noqa: E402
from core.commands import handle, is_online  # noqa: E402
from core.engine import respond  # noqa: E402


class TestLanguageLock(unittest.TestCase):
    def test_detect(self):
        self.assertEqual(language.detect("ආයුබෝවන්"), language.SINHALA)
        self.assertEqual(language.detect("mata udaw karanna"),
                         language.SINGLISH)
        self.assertEqual(language.detect("what time is it"),
                         language.ENGLISH)

    def test_sinhala_reply_stays_sinhala(self):
        reply = handle("වෙලාව")
        self.assertTrue(any("\u0d80" <= c <= "\u0dff" for c in reply))

    def test_singlish_reply_stays_singlish(self):
        self.assertIn("Dan welawa", handle("welawa kiyada"))
        self.assertIn("udaw", handle("udaw").lower())

    def test_english_still_works(self):
        self.assertIn("Commands:", handle("help"))
        self.assertIn("The time is", handle("time"))

    def test_system_prompt_lock(self):
        self.assertIn("Singlish", language.system_prompt("singlish"))
        self.assertIn("Sinhala script", language.system_prompt("si"))


class TestCommandsAndBrain(unittest.TestCase):
    def test_greeting_and_smalltalk(self):
        self.assertIn("JARVIS", handle("ayubowan"))
        self.assertIn("hodai", handle("kohomada"))
        self.assertIn("JARVIS", handle("oya kawda"))

    def test_arithmetic_offline(self):
        self.assertIn("17", handle("12 + 5 kiyada"))
        self.assertIn("ba", handle("10 / 0 kiyada"))

    def test_unknown_falls_back_in_user_language(self):
        self.assertIn("therenne na", handle("xyzzy plugh mata"))
        self.assertIn("don't understand", handle("blah blah"))

    def test_exit(self):
        self.assertEqual(handle("exit"), "EXIT")

    def test_is_online_returns_bool(self):
        self.assertIsInstance(is_online(timeout=0.5), bool)

    def test_brain_none_for_unknown(self):
        self.assertIsNone(brain.reply("quantum chromodynamics please"))


class TestSmallTalkAndFuzzy(unittest.TestCase):
    def test_dulanjan_live_test_messages(self):
        # Exact messages from his 2026-12-25 phone test.
        self.assertIn("sathutak", handle("Hodai"))
        reply = handle("Oyata karanna puluwan dewal monawada?")
        self.assertIn("karanna puluwan dewal", reply)
        self.assertIn("welawa", reply.lower())
        self.assertNotIn("therenne na", reply)

    def test_smalltalk_intents(self):
        self.assertIn("kamak na", handle("bohoma sthuthi"))
        self.assertIn("welcome", handle("thank you very much"))
        self.assertIn("hodai", handle("oyata kohomada"))
        self.assertIn("JARVIS", handle("oyage nama mokakda"))
        self.assertIn("assistant", handle("oya mokakda karanne"))
        self.assertIn("udaw", handle("mata udaw karanna puluwanda"))
        self.assertIn("igena ganna", handle("oya smart da"))
        self.assertIn("paththe innawa", handle("mata adarei"))
        self.assertIn("Parissamin inna", handle("bye"))
        self.assertIn("Parissamin", handle("parissamin inna"))
        self.assertIn("Virus", handle("joke ekak kiyanna"))
        self.assertIn("Kathawa", handle("kathawak kiyanna"))
        self.assertIn("sathutak", handle("niyamayi"))
        self.assertIn("JARVIS", handle("suba udasanak"))

    def test_smalltalk_sinhala_script(self):
        reply = handle("හොඳයි")
        self.assertTrue(any("\u0d80" <= c <= "\u0dff" for c in reply))
        self.assertIn("කරන්න පුළුවන් දේවල්",
                      handle("ඔයාට කරන්න පුළුවන් දේවල් මොනවද?"))

    def test_fuzzy_commands(self):
        self.assertIn("Dan welawa", handle("mata welawa kiyanna puluwanda"))
        self.assertIn("Ada", handle("ada dinaya mokakda"))
        self.assertIn("Dan welawa", handle("dan welawa keeyada kiyanna"))
        self.assertTrue(handle("mage reminders balanna"))
        self.assertTrue(handle("satahan tika balanna"))
        self.assertIn("check", handle("diagnose ekak karanna"))
        self.assertIn("templates", handle("privacy eka kohomada"))
        self.assertIn("model", handle("model eka mokakda").lower())
        self.assertIn("Mata karanna puluwan", handle("udawwak denna"))

    def test_friendlier_fallback_suggests_examples(self):
        reply = handle("xyzzy plugh mata")
        self.assertIn("therenne na", reply)
        self.assertIn("welawa kiyada", reply)


class TestDubaiTime(unittest.TestCase):
    """2026-12-26 screenshot: UTC 1:09 AM shown, Dubai was 5:10 AM;
    'E kohe welawada?' got an English reply."""

    def test_clock_converts_utc_to_dubai(self):
        from datetime import datetime, timezone
        utc = datetime(2026, 12, 26, 1, 10, tzinfo=timezone.utc)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("JARVIS_TZ", None)
            dubai = clock.now(utc_now=utc)
        self.assertEqual((dubai.hour, dubai.minute), (5, 10))
        self.assertEqual(clock.place("singlish"), "Dubai")

    def test_clock_env_override_and_fixed_fallback(self):
        from datetime import datetime, timezone
        utc = datetime(2026, 12, 26, 1, 10, tzinfo=timezone.utc)
        with mock.patch.dict(os.environ,
                             {"JARVIS_TZ": "Asia/Colombo"}):
            self.assertEqual(clock.now(utc_now=utc).hour, 6)
            self.assertEqual(clock.place("singlish"), "Sri Lanka")
        # Fixed-offset fallback works even without zoneinfo/tzdata.
        with mock.patch.object(clock, "ZoneInfo", None), \
                mock.patch.dict(os.environ,
                                {"JARVIS_TZ": "Asia/Dubai"}):
            self.assertEqual(clock.now(utc_now=utc).hour, 5)

    def test_time_reply_names_dubai(self):
        self.assertIn("Dubai wala", handle("Dan welawa kiyada"))
        self.assertIn("Dubai", handle("time"))
        self.assertIn("Dubai wala", handle("ada dinaya mokakda"))

    def test_screenshot_phrases_are_singlish(self):
        for phrase in ("E kohe welawada?", "E mona rate welawada?"):
            self.assertEqual(language.detect(phrase),
                             language.SINGLISH)
            reply = handle(phrase)
            self.assertIn("Me Dubai welawa", reply)
            self.assertNotIn("The time is", reply)

    def test_place_time_sinhala_and_english(self):
        self.assertIn("ඩුබායි", handle("ඒ කොහේ වෙලාවද?"))
        self.assertIn("Dubai time",
                      handle("what country is that time in?"))


class TestMemoryNotesReminders(unittest.TestCase):
    def test_remember_recall_forget_singlish(self):
        handle("mage nama Dulanjan mathaka thiyanna")
        self.assertIn("Dulanjan", handle("mage nama mokakda"))
        handle("amathaka karanna nama")
        # Name defaults to Dulanjan even with no saved fact.
        self.assertIn("Dulanjan", handle("mage nama mokakda"))

    def test_remember_recall_english(self):
        handle("remember my city is Dubai")
        self.assertIn("Dubai", handle("what is my city"))

    def test_notes_and_reminders(self):
        handle("satahana kiri ganna")
        self.assertIn("kiri ganna", handle("satahan"))
        handle("mathak karanna heta gym yanna")
        self.assertIn("gym", handle("reminders"))
        self.assertIn("iwara", handle("reminder 1 iwarai"))
        self.assertIn("mukuth na", handle("reminders balanna"))

    def test_corrupt_memory_self_repairs(self):
        path = memory.memory_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{not json!!", encoding="utf-8")
        self.assertEqual(memory.all_facts(), {})  # no crash
        backups = list(path.parent.glob("user_memory.corrupt-*.json"))
        self.assertTrue(backups)  # original kept as backup
        memory.remember("name", "Dulanjan")  # works again after repair
        self.assertEqual(memory.recall("name"), "Dulanjan")

    def test_history_optional(self):
        respond("welawa")
        data = json.loads(memory.memory_file().read_text(encoding="utf-8"))
        self.assertTrue(data["history"])
        os.environ["JARVIS_HISTORY"] = "off"
        try:
            before = len(data["history"])
            respond("welawa")
            data = json.loads(
                memory.memory_file().read_text(encoding="utf-8"))
            self.assertEqual(len(data["history"]), before)
        finally:
            os.environ.pop("JARVIS_HISTORY", None)


class TestLearning(unittest.TestCase):
    def test_teach_and_recall_singlish(self):
        reply = handle(
            "igena ganna: mage ballage nama mokakda = Rocky kiyana balla")
        self.assertIn("Igena gaththa", reply)
        self.assertIn("Rocky kiyana balla",
                      handle("mage ballage nama mokakda"))
        # Slight variation still matches (punctuation/extra words).
        self.assertIn("Rocky kiyana balla",
                      handle("Mage ballage nama mokakda?? kiyanna"))

    def test_teach_sinhala_script_and_english(self):
        handle("ඉගෙන ගන්න: මගේ ගම මොකක්ද = හෝමාගම")
        self.assertIn("හෝමාගම", handle("මගේ ගම මොකක්ද"))
        handle("learn: what is my favourite colour = blue")
        self.assertIn("blue", handle("What is my favourite colour?"))

    def test_unknown_then_teach_with_uththare(self):
        reply = handle("mage sahodarayage nama mokakda")
        self.assertIn("danne na", reply)
        self.assertIn("ugannanna", reply)
        self.assertIn("Igena gaththa", handle("uththare: Nimal"))
        self.assertIn("Nimal", handle("mage sahodarayage nama mokakda"))

    def test_correction_updates_last_learned(self):
        handle("igena ganna: mage wayasa kiyada = awurudu 20")
        self.assertIn("awurudu 20", handle("mage wayasa kiyada"))
        handle("waradi, hari uththare awurudu 25")
        self.assertIn("awurudu 25", handle("mage wayasa kiyada"))

    def test_list_and_forget_learned(self):
        handle("igena ganna: mage gedara koheda = Dubai wala")
        listing = handle("igena gath dewal")
        self.assertIn("ugannapu dewal", listing)
        self.assertIn("Dubai wala", listing)
        self.assertIn("amathaka kala",
                      handle("igena gath eka amathaka karanna: "
                             "mage gedara koheda"))
        self.assertIn("therenne na", handle("mage gedara koheda"))

    def test_learned_caps_and_lengths(self):
        self.assertEqual(memory.MAX_LEARNED, 500)
        reply = handle("igena ganna: " + "x" * 400 + " = y")
        self.assertIn("diga wadiyi", reply)


class TestSearch(unittest.TestCase):
    """Internet search: mocked network, learning still wins."""

    def setUp(self):
        os.environ["JARVIS_SEARCH"] = "on"

    def tearDown(self):
        os.environ["JARVIS_SEARCH"] = "off"

    def test_duckduckgo_parsing(self):
        payload = {"AbstractText": "Colombo is a city in Sri Lanka.",
                   "AbstractSource": "Wikipedia",
                   "AbstractURL": "https://en.wikipedia.org/wiki/Colombo"}
        with mock.patch.object(search, "_fetch_json",
                               return_value=payload):
            result = search.search("Colombo", "en")
        self.assertIn("Colombo is a city", result["answer"])
        self.assertEqual(result["source"], "Wikipedia")
        self.assertIn("wikipedia.org", result["link"])

    def test_wikipedia_summary_parsing(self):
        def fake_fetch(url):
            if "duckduckgo" in url:
                return {}
            return {"extract": "Albert Einstein was a physicist.",
                    "content_urls": {"desktop": {
                        "page": "https://en.wikipedia.org/wiki/"
                                "Albert_Einstein"}}}
        with mock.patch.object(search, "_fetch_json",
                               side_effect=fake_fetch):
            result = search.search("Albert Einstein", "singlish")
        self.assertIn("physicist", result["answer"])
        self.assertEqual(result["source"], "Wikipedia")

    def test_offline_returns_none(self):
        with mock.patch.object(search, "_fetch_json",
                               side_effect=OSError("offline")):
            self.assertIsNone(search.search("Albert Einstein", "en"))

    def test_search_disabled_by_env(self):
        os.environ["JARVIS_SEARCH"] = "off"
        self.assertFalse(search.enabled())
        self.assertIsNone(search.search("Colombo", "en"))
        self.assertIn("off", handle("hoyanna: Colombo"))

    def test_explicit_search_command(self):
        found = {"answer": "Einstein was a physicist.",
                 "source": "Wikipedia",
                 "link": "https://en.wikipedia.org/wiki/Albert_Einstein"}
        with mock.patch.object(commands.search, "search",
                               return_value=found):
            reply = handle("hoyanna: Albert Einstein")
            self.assertIn("physicist", reply)
            self.assertIn("Moolashraya: Wikipedia", reply)
            reply = handle("internet eken hoyanna Albert Einstein")
            self.assertIn("physicist", reply)
            reply = handle("search: Albert Einstein")
            self.assertIn("Source: Wikipedia", reply)

    def test_unknown_question_searches_then_teaches(self):
        found = {"answer": "Sri Jayawardenepura Kotte.",
                 "source": "DuckDuckGo", "link": ""}
        with mock.patch.object(commands.search, "search",
                               return_value=found):
            reply = handle("Sri Lanka aganuwara mokakda?")
            self.assertIn("Kotte", reply)
        # Not found / offline: existing teach flow still answers.
        with mock.patch.object(commands.search, "search",
                               return_value=None):
            reply = handle("mage gedara koheda")
            self.assertIn("therenne na", reply)

    def test_learned_answer_beats_search(self):
        handle("igena ganna: mage kamathima paata mokakda = nil paata")
        with mock.patch.object(commands.search, "search") as mocked:
            reply = handle("mage kamathima paata mokakda?")
            self.assertIn("nil paata", reply)
            mocked.assert_not_called()

    def test_singlish_query_cleaning(self):
        # 2026-12-26 screenshot: these found nothing before.
        self.assertEqual(
            search.clean_query("Dubai thiyenne koheda?"), "Dubai")
        self.assertEqual(
            search.clean_query("Albert Einstein kawda?"),
            "Albert Einstein")
        self.assertEqual(
            search.clean_query("Sri Lanka aganuwara mokakda?"),
            "capital of Sri Lanka")
        self.assertEqual(
            search.clean_query("Dubai wala janadhipathi kawda?"),
            "president of Dubai")

    def test_dubai_where_question_searches(self):
        found = {"answer": "Dubai is a city in the UAE.",
                 "source": "Wikipedia", "link": ""}
        with mock.patch.object(commands.search, "search",
                               return_value=found) as mocked:
            reply = handle("Dubai thiyenne koheda?")
            mocked.assert_called()
            self.assertIn("UAE", reply)
            self.assertIn("Moolashraya", reply)

    def test_self_location_answers_directly(self):
        with mock.patch.object(commands.search, "search") as mocked:
            reply = handle("Dan oya inna rata mokakda?")
            self.assertIn("cloud server", reply)
            self.assertIn("Dubai", reply)
            self.assertNotIn("therenne na", reply)
            mocked.assert_not_called()
        self.assertIn("cloud server",
                      handle("Oya kohe innawada?"))
        self.assertIn("cloud server", handle("Where are you?"))

    def test_help_and_privacy_mention_search(self):
        self.assertIn("hoyanna:", handle("udaw"))
        self.assertIn("JARVIS_SEARCH=off", handle("privacy"))


class TestModelInterface(unittest.TestCase):
    def setUp(self):
        model._cache.clear()

    def tearDown(self):
        os.environ.pop("JARVIS_MODEL", None)
        model._cache.clear()

    def test_default_rule_model_offline(self):
        self.assertIn("rule", model.status())
        self.assertIn("ready", model.status())

    def test_missing_rwkv_falls_back_in_sinhala(self):
        os.environ["JARVIS_MODEL"] = "rwkv"
        os.environ.pop("JARVIS_RWKV_MODEL", None)
        reply = model.generate("mata mokak hari kiyanna", "singlish")
        self.assertIn("RWKV", reply)          # clear explanation
        self.assertIn("therenne na", reply)   # rule brain still answered

    def test_missing_gpt4all_falls_back(self):
        os.environ["JARVIS_MODEL"] = "gpt4all"
        os.environ.pop("JARVIS_GPT4ALL_MODEL", None)
        reply = model.generate("hello there friend", "en")
        self.assertIn("GPT4All", reply)

    def test_api_without_key_never_calls_network(self):
        os.environ["JARVIS_MODEL"] = "deepseek"
        os.environ.pop("JARVIS_API_KEY", None)
        self.assertIn("not set up", model.status())
        reply = model.generate("mata udaw karanna", "singlish")
        self.assertIn("API key", reply)

    def test_unknown_model_name_uses_rule_brain(self):
        os.environ["JARVIS_MODEL"] = "something-new"
        self.assertIn("rule", model.status())


class TestHealthAndVoice(unittest.TestCase):
    def test_diagnose_runs(self):
        report = health.diagnose()
        text = "\n".join(report)
        self.assertIn("Memory: OK", text)
        self.assertIn("AI model:", text)
        self.assertIn("Privacy:", text)

    def test_voice_fallbacks_do_not_crash(self):
        self.assertIn(stt.available_engine(),
                      (None, "faster-whisper", "vosk"))
        self.assertIsInstance(tts.speak("test"), bool)
        self.assertIsInstance(tts.available_engine(), str)

    def test_engine_never_crashes(self):
        self.assertIn("Dan welawa", respond("welawa"))
        self.assertTrue(respond(""))
        self.assertTrue(respond(None))


class TestServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import server as server_module
        cls.module = server_module
        os.environ["JARVIS_TOKEN"] = "test-token-123"
        cls.httpd = server_module.make_server("127.0.0.1", 0)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever,
                                      daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        os.environ.pop("JARVIS_TOKEN", None)

    def _post(self, path, payload, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        request = urllib.request.Request(
            "http://127.0.0.1:%d%s" % (self.port, path),
            data=json.dumps(payload).encode("utf-8"), headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.loads(
                    response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_health_open(self):
        with urllib.request.urlopen(
                "http://127.0.0.1:%d/health" % self.port,
                timeout=5) as response:
            self.assertEqual(response.status, 200)

    def test_token_rejected(self):
        status, _ = self._post("/api/chat", {"message": "welawa"})
        self.assertEqual(status, 401)
        status, _ = self._post("/api/chat", {"message": "welawa"},
                               token="wrong-token")
        self.assertEqual(status, 401)

    def test_chat_with_token_singlish(self):
        status, data = self._post("/api/chat", {"message": "welawa"},
                                  token="test-token-123")
        self.assertEqual(status, 200)
        self.assertIn("Dan welawa", data["reply"])

    def test_command_alias_still_works(self):
        status, data = self._post("/command", {"message": "time"},
                                  token="test-token-123")
        self.assertEqual(status, 200)
        self.assertIn("The time is", data["reply"])

    def _post_audio(self, body, token=None):
        headers = {"Content-Type": "audio/mp4"}
        if token:
            headers["Authorization"] = "Bearer " + token
        request = urllib.request.Request(
            "http://127.0.0.1:%d/api/transcribe" % self.port,
            data=body, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.loads(
                    response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_transcribe_requires_token(self):
        status, _ = self._post_audio(b"fake-audio")
        self.assertEqual(status, 401)
        status, _ = self._post_audio(b"fake-audio", token="wrong")
        self.assertEqual(status, 401)

    def test_transcribe_empty_and_too_large(self):
        status, data = self._post_audio(b"", token="test-token-123")
        self.assertEqual(status, 400)
        self.assertIn("Audio", data["error"])
        # Declare an oversize body without sending it all: the server
        # rejects on Content-Length alone (sending 2 MB would race the
        # 413 response and break the pipe).
        import http.client
        conn = http.client.HTTPConnection("127.0.0.1", self.port,
                                          timeout=5)
        conn.putrequest("POST", "/api/transcribe")
        conn.putheader("Content-Type", "audio/mp4")
        conn.putheader("Authorization", "Bearer test-token-123")
        conn.putheader("Content-Length",
                       str(self.module._MAX_AUDIO + 1))
        conn.endheaders(b"x")
        response = conn.getresponse()
        data = json.loads(response.read().decode("utf-8"))
        conn.close()
        self.assertEqual(response.status, 413)
        self.assertIn("lokui", data["error"])

    def test_transcribe_unavailable_is_graceful_singlish(self):
        with mock.patch.object(
                self.module, "transcribe_bytes",
                side_effect=stt.SpeechUnavailable(
                    "Server eke speech engine eka install wela na.")):
            status, data = self._post_audio(
                b"fake-audio", token="test-token-123")
        self.assertEqual(status, 503)
        self.assertIn("speech engine", data["error"])

    def test_transcribe_success_returns_text(self):
        with mock.patch.object(
                self.module, "transcribe_bytes",
                return_value=("welawa kiyada", "si")) as mocked:
            status, data = self._post_audio(
                b"fake-audio", token="test-token-123")
        self.assertEqual(status, 200)
        self.assertEqual(data["text"], "welawa kiyada")
        self.assertEqual(data["language"], "si")
        mocked.assert_called_once_with(b"fake-audio")

    def _post_photo(self, body, ctype="image/png", token=None):
        headers = {"Content-Type": ctype}
        if token:
            headers["Authorization"] = "Bearer " + token
        request = urllib.request.Request(
            "http://127.0.0.1:%d/api/photo" % self.port,
            data=body, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=5) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    _PNG = b"\x89PNG\r\n\x1a\n" + b"fake-png-body"

    def test_photo_requires_token(self):
        status, _ = self._post_photo(self._PNG)
        self.assertEqual(status, 401)

    def test_photo_bad_type_and_empty(self):
        status, data = self._post_photo(
            b"not an image", token="test-token-123")
        self.assertEqual(status, 400)
        self.assertIn("photo ekak newei", data["error"])
        status, data = self._post_photo(b"", token="test-token-123")
        self.assertEqual(status, 400)

    def test_photo_success_mocked_vision(self):
        with mock.patch.object(
                self.module.photo, "describe_photo",
                return_value="Photo eke ballo dennek innawa.") as m:
            status, data = self._post_photo(
                self._PNG, token="test-token-123")
        self.assertEqual(status, 200)
        self.assertIn("ballo", data["reply"])
        m.assert_called_once()

    def test_photo_no_key_honest_error(self):
        from core.models.base import ModelUnavailable
        with mock.patch.object(
                self.module.photo, "describe_photo",
                side_effect=ModelUnavailable(
                    "API key ekak set karala na.")):
            status, data = self._post_photo(
                self._PNG, token="test-token-123")
        self.assertEqual(status, 503)
        self.assertIn("API key", data["error"])

    def test_photo_vision_payload_image_url(self):
        # describe_image sends image_url data URI to the brain.
        from core.models.api import ApiModel
        captured = {}
        def fake_completion(self2, messages, **kw):
            captured["messages"] = messages
            return {"content": "Wistharaya hari."}
        with mock.patch.object(ApiModel, "_completion",
                               fake_completion):
            out = ApiModel().describe_image(self._PNG, "image/png")
        self.assertIn("Wistharaya", out)
        content = captured["messages"][1]["content"]
        self.assertEqual(content[1]["type"], "image_url")
        self.assertTrue(content[1]["image_url"]["url"].startswith(
            "data:image/png;base64,"))

    def test_transcribe_bytes_without_engine_never_crashes(self):
        # Simulate faster-whisper not installed: clear Singlish error.
        with mock.patch.dict(sys.modules, {"faster_whisper": None}):
            with self.assertRaises(stt.SpeechUnavailable) as ctx:
                stt.transcribe_bytes(b"fake-audio")
        self.assertIn("speech engine", str(ctx.exception))
        with self.assertRaises(stt.SpeechUnavailable):
            stt.transcribe_bytes(b"")


class _FakeCursor:
    def __init__(self, row):
        self._row = row

    def fetchone(self):
        return self._row


class _FakeConn:
    """In-memory stand-in for a psycopg connection (one-row table)."""

    def __init__(self, store):
        self.store = store

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        if sql.startswith("CREATE"):
            return _FakeCursor(None)
        if sql.startswith("SELECT"):
            data = self.store.get("data")
            return _FakeCursor((data,) if data is not None else None)
        if sql.startswith("INSERT"):
            self.store["data"] = params[0]
            return _FakeCursor(None)
        raise AssertionError("unexpected SQL: " + sql)


class TestPermanentMemory(unittest.TestCase):
    """DATABASE_URL backend: survives restarts, falls back safely."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="jarvis-db-test-")
        self.store = {}
        env = mock.patch.dict(os.environ, {
            "JARVIS_DATA_DIR": self.tmp,
            "DATABASE_URL": "postgresql://user:pass@host/db",
        })
        env.start()
        self.addCleanup(env.stop)
        connect = mock.patch.object(
            memory, "_connect", lambda: _FakeConn(self.store))
        connect.start()
        self.addCleanup(connect.stop)

    def test_save_load_survives_file_loss(self):
        memory.remember("name", "Dulanjan")
        memory.learn("mage kamathima paata mokakda", "nil paata")
        self.assertIn("Dulanjan", self.store["data"])
        # Simulate a cloud restart wiping the filesystem.
        memory.memory_file().unlink()
        self.assertEqual(memory.recall("name"), "Dulanjan")
        found = memory.find_learned("mage kamathima paata mokakda")
        self.assertEqual(found["a"], "nil paata")
        self.assertEqual(memory.backend_name(), "database (permanent)")

    def test_seeds_database_from_local_file(self):
        local = memory._empty()
        local["facts"]["city"] = "Dubai"
        memory._save_file(local)
        self.assertEqual(memory.recall("city"), "Dubai")
        self.assertIn("Dubai", self.store["data"])  # seeded into DB

    def test_unreachable_database_falls_back_and_retries(self):
        def boom():
            raise ConnectionError("db down")

        with mock.patch.object(memory, "_connect", boom):
            memory.remember("name", "Dulanjan")  # file fallback, no crash
            self.assertEqual(memory.recall("name"), "Dulanjan")
        self.assertNotIn("data", self.store)
        memory.remember("city", "Dubai")  # next save retries the DB
        self.assertIn("Dubai", self.store["data"])
        self.assertIn("Dulanjan", self.store["data"])

    def test_no_database_url_uses_local_file(self):
        with mock.patch.dict(os.environ, {"DATABASE_URL": ""}):
            self.assertEqual(memory.backend_name(), "local file")
            memory.remember("name", "Dulanjan")
            self.assertEqual(memory.recall("name"), "Dulanjan")
        self.assertNotIn("data", self.store)

    def test_postgres_scheme_normalized(self):
        with mock.patch.dict(
                os.environ, {"DATABASE_URL": "postgres://u:p@h/db"}):
            self.assertTrue(
                memory.database_url().startswith("postgresql://"))


class _FakeApiResponse:
    def __init__(self, payload):
        self._body = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self._body


class TestApiBrainAndHistory(unittest.TestCase):
    """Free API brain + permanent history (mocked HTTP, no network).

    Dulanjan's requirement: talk through a free API now, remove it
    later, and JARVIS must still remember everything - never start
    from zero again.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="jarvis-api-test-")
        env = mock.patch.dict(os.environ, {
            "JARVIS_DATA_DIR": self.tmp,
            "JARVIS_SEARCH": "off",
            "DATABASE_URL": "",
        })
        env.start()
        self.addCleanup(env.stop)
        for key in ("JARVIS_MODEL", "JARVIS_API_KEY",
                    "JARVIS_API_BASE", "JARVIS_API_MODEL",
                    "JARVIS_HISTORY"):
            os.environ.pop(key, None)
        model._cache.clear()
        self.addCleanup(model._cache.clear)

    def _enable_api(self):
        os.environ["JARVIS_MODEL"] = "api"
        os.environ["JARVIS_API_KEY"] = "test-key-not-real"
        model._cache.clear()

    def _ok_response(self, text="Hari, mama eka karannam."):
        return _FakeApiResponse(
            {"choices": [{"message": {"content": text}}]})

    def test_capabilities_variant_from_screenshot(self):
        reply = handle("Oyata monada karanna puluwan?")
        self.assertIn("karanna puluwan dewal", reply)
        self.assertNotIn("therenne na", reply)
        self.assertIn("history balanna", reply)

    def test_api_success_with_memory_and_history_context(self):
        # Talk + teach in rule mode first: this must reach the API.
        handle("mage nama Dulanjan mathaka thiyanna")
        respond("welawa kiyada")
        self._enable_api()
        captured = {}

        def fake_urlopen(request, timeout=None):
            captured["url"] = request.full_url
            captured["auth"] = request.headers.get("Authorization")
            captured["timeout"] = timeout
            captured["payload"] = json.loads(
                request.data.decode("utf-8"))
            return self._ok_response("Hari Dulanjan, kiyanna.")

        with mock.patch("core.models.api.urllib.request.urlopen",
                        side_effect=fake_urlopen):
            reply = handle("mata heta wada gana plan ekak gana "
                           "hithanna deyak thiyenawa")
        self.assertEqual(reply, "Hari Dulanjan, kiyanna.")
        self.assertEqual(
            captured["url"],
            "https://api.groq.com/openai/v1/chat/completions")
        self.assertEqual(captured["auth"], "Bearer test-key-not-real")
        self.assertEqual(captured["timeout"], 15)
        payload = captured["payload"]
        self.assertEqual(payload["model"], "openai/gpt-oss-120b")
        messages = payload["messages"]
        self.assertIn("Singlish", messages[0]["content"])
        self.assertIn("nama: Dulanjan", messages[0]["content"])
        contents = [m["content"] for m in messages]
        self.assertTrue(any("welawa kiyada" in c for c in contents))
        self.assertIn("plan ekak", contents[-1])

    def test_learned_answer_beats_api(self):
        handle("igena ganna: mage kamathima paata mokakda = nil paata")
        self._enable_api()
        with mock.patch("core.models.api.urllib.request.urlopen") as net:
            reply = handle("mage kamathima paata mokakda?")
        self.assertIn("nil paata", reply)
        net.assert_not_called()

    def test_api_failure_falls_back_with_note(self):
        self._enable_api()
        with mock.patch(
                "core.models.api.urllib.request.urlopen",
                side_effect=urllib.error.URLError("down")):
            reply = handle("mata aluth idea ekak gana kiyanna")
        self.assertIn("API ekata sambandha wenna bari una", reply)
        self.assertIn("therenne na", reply)  # teach fallback kept
        self.assertTrue(memory.last_unknown())

    def test_api_rate_limit_note(self):
        self._enable_api()
        error = urllib.error.HTTPError(
            "https://api.groq.com", 429, "rate", None, None)
        with mock.patch("core.models.api.urllib.request.urlopen",
                        side_effect=error):
            reply = handle("mata aluth idea ekak gana wisthara karanna")
        self.assertIn("limit", reply)

    def test_api_without_key_no_network_rule_fallback(self):
        os.environ["JARVIS_MODEL"] = "api"
        os.environ.pop("JARVIS_API_KEY", None)
        model._cache.clear()
        self.assertFalse(model.api_configured())
        self.assertIn("not set up", model.status())
        self.assertIn("JARVIS_API_KEY", model.status())
        with mock.patch("core.models.api.urllib.request.urlopen") as net:
            reply = handle("mata aluth idea ekak gana kiyanna")
        net.assert_not_called()
        self.assertIn("therenne na", reply)

    def test_history_saved_capped_and_truncated(self):
        for i in range(205):
            memory.add_history("prashnaya %d" % i, "uththare %d" % i)
        history = memory.all_history()
        self.assertEqual(len(history), 200)
        self.assertEqual(history[0]["user"], "prashnaya 5")
        self.assertTrue(history[-1]["at"])  # timestamp saved
        memory.add_history("x" * 5000, "y" * 5000)
        last = memory.all_history(limit=1)[0]
        self.assertEqual(len(last["user"]),
                         memory.MAX_HISTORY_USER_LEN)
        self.assertEqual(len(last["jarvis"]),
                         memory.MAX_HISTORY_REPLY_LEN)

    def test_history_recall_after_brain_swap(self):
        # Simulate a conversation held through the API brain...
        memory.add_history("mata gym plan ekak hadanna",
                           "Hari, mehema karanna...")
        memory.add_history("heta udeta mokada karanne",
                           "Api heta balamu.")
        # ...then the API is removed: rule brain only.
        os.environ.pop("JARVIS_MODEL", None)
        os.environ.pop("JARVIS_API_KEY", None)
        model._cache.clear()
        reply = handle("api kalin katha kale mokakda?")
        self.assertIn("gym plan", reply)
        self.assertIn("heta udeta", reply)
        self.assertNotIn("therenne na", reply)
        view = handle("history balanna")
        self.assertIn("gym plan", view)
        self.assertIn("JARVIS:", view)
        self.assertIn("gym plan", handle("කලින් කතා කළේ මොකක්ද?"))

    def test_clear_history_keeps_facts_and_learned(self):
        handle("mage nama Dulanjan mathaka thiyanna")
        handle("igena ganna: mage paata mokakda = nil")
        respond("welawa kiyada")
        self.assertTrue(memory.all_history())
        reply = respond("history makanna")
        self.assertIn("makuwa", reply)
        # The clear turn itself must not resurrect an entry.
        self.assertEqual(memory.all_history(), [])
        self.assertEqual(memory.recall("nama"), "Dulanjan")
        self.assertIsNotNone(memory.find_learned("mage paata mokakda"))
        self.assertIn("mukuth na", handle("history balanna"))

    def test_privacy_and_diagnose_mention_api_when_on(self):
        self.assertNotIn("API provider", handle("privacy"))
        self._enable_api()
        privacy = handle("privacy")
        self.assertIn("API provider", privacy)
        self.assertIn("JARVIS_SEARCH=off", privacy)
        report = "\n".join(health.diagnose())
        self.assertIn("History:", report)
        self.assertIn("Free API brain eka ON", report)
        self.assertIn("gpt-oss-120b", report)


class TestSelfUpdateProposals(unittest.TestCase):
    """JARVIS proposes code changes; Dulanjan approves (mocked GH).

    His rule: like a post upload, JARVIS must ask permission first
    and he reviews before anything is applied.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="jarvis-proposal-test-")
        env = mock.patch.dict(os.environ, {
            "JARVIS_DATA_DIR": self.tmp,
            "JARVIS_SEARCH": "off",
            "DATABASE_URL": "",
        })
        env.start()
        self.addCleanup(env.stop)
        for key in ("JARVIS_MODEL", "JARVIS_API_KEY",
                    "JARVIS_GITHUB_TOKEN", "JARVIS_GITHUB_REPO"):
            os.environ.pop(key, None)
        model._cache.clear()
        self.addCleanup(model._cache.clear)

    def _make(self, title="Photo tool eka"):
        return proposals.create_proposal(
            title, "Photo hadanna puluwan tool ekak.",
            [{"path": "core/photo.py",
              "content": '"""Photo tool."""\n\n\ndef make():\n'
                         '    return "photo"\n'}],
            risks="Internet one.", request="photo tool ekak add karanna")

    def test_create_store_list_and_summary(self):
        proposal = self._make()
        self.assertEqual(proposal["status"], "pending")
        self.assertEqual(len(proposals.pending_proposals()), 1)
        # Stored in permanent memory document, survives reload.
        self.assertEqual(proposals.get_proposal(1)["title"],
                         "Photo tool eka")
        summary = proposals.summary_text(proposal)
        self.assertIn("Proposal #1", summary)
        self.assertIn("core/photo.py", summary)
        self.assertIn("mukuth apply kale na", summary)
        self.assertIn("allow karanna", summary)
        listing = handle("proposals balanna")
        self.assertIn("#1 [pending] Photo tool eka", listing)

    def test_validation_rejects_unsafe_proposals(self):
        bad = [
            # syntax error
            [{"path": "core/x.py", "content": "def broken(:\n"}],
            # outside allowlist
            [{"path": ".env", "content": "SECRET=1\n"}],
            [{"path": "Dockerfile", "content": "FROM python\n"}],
            [{"path": "server.py", "content": "x = 1\n"}],
            [{"path": "../core/x.py", "content": "x = 1\n"}],
            # the approval gate itself
            [{"path": "core/proposals.py", "content": "x = 1\n"}],
            # secret-looking content
            [{"path": "core/x.py",
              "content": "JARVIS_API_KEY = 'abcd1234efgh5678'\n"}],
            [{"path": "core/x.py",
              "content": "TOKEN = 'ghp_1234567890abcdefghij'\n"}],
        ]
        for files in bad:
            with self.assertRaises(proposals.ProposalError):
                proposals.create_proposal("t", "e", files)
        self.assertEqual(proposals.all_proposals(), [])

    def test_approve_without_token_waits(self):
        self._make()
        reply = handle("proposal 1 allow karanna")
        self.assertIn("approve kala", reply)
        self.assertIn("JARVIS_GITHUB_TOKEN", reply)
        self.assertIn("apply une na", reply)
        self.assertEqual(proposals.get_proposal(1)["status"],
                         "approved_awaiting_token")

    def test_chat_approve_exact_screenshot_phrase(self):
        # 2026-12-26 screenshot: "Proposal 1 allow karanna." with
        # trailing period fell through to Gemini, which told him
        # to tap a card he could not see. It must approve for real.
        self._make()
        reply = handle("Proposal 1 allow karanna.")
        self.assertIn("approve kala", reply)
        self.assertEqual(proposals.get_proposal(1)["status"],
                         "approved_awaiting_token")
        # Variants: # sign, "eka", trailing !, reject with period.
        self._make()
        self.assertIn("reject kala", handle("Proposal #2 eka epa."))
        self.assertEqual(proposals.get_proposal(2)["status"],
                         "rejected")
        self.assertIn("#1", handle("proposals balanna."))
        # Card lives in the bottom sheet (not inline in chat)
        # and is rebuilt (not shown-once) on every load.
        html = pathlib.Path("web/index.html").read_text(
            encoding="utf-8")
        self.assertIn('<div id="proposals">', html)
        self.assertLess(html.index('id="form"'),
                        html.index('id="proposals"'))
        # Cards rebuild every load (Kali cards kept separate).
        self.assertIn("proposalsBox.innerHTML = '';", html)
        self.assertIn("scheduledBox.innerHTML = '';", html)
        self.assertNotIn("shownProposals", html)

    def test_allow_wording_variants_actually_approve(self):
        # 2027-01-02: Gmail #7/#8 stayed pending after Dulanjan
        # allowed them - only the exact phrase matched before.
        for i in range(3):
            proposals.create_proposal(
                "Gmail %d" % (i + 1), "e",
                [{"path": "core/g%d.py" % i, "content": "x = 1\n"}],
                request="gmail req %d" % i)
        self.assertIn("approve kala",
                      handle("allow karanna proposal 1"))
        self.assertIn("approve kala",
                      handle("proposal 2 ekata allow karanna"))
        self.assertIn("approve kala",
                      handle("3 allow karanna please"))
        self.assertEqual(
            [p["status"] for p in proposals.all_proposals()],
            ["approved_awaiting_token"] * 3)
        # Status questions answer from real data, never re-decide.
        self.assertIn("#1 [approved_awaiting_token]",
                      handle("proposals status monawada"))
        why = handle("ai proposal 2 allow une naththe")
        self.assertIn("Proposal #2", why)
        self.assertIn("allow wela iwarai", why)

    def test_allow_both_bare_and_duplicate_guard(self):
        self._make()
        # Same title while pending: no second pending copy.
        again = proposals.create_proposal(
            "Photo tool eka", "e",
            [{"path": "core/photo2.py", "content": "x = 1\n"}])
        self.assertEqual(again["id"], 1)
        self.assertEqual(len(proposals.all_proposals()), 1)
        proposals.create_proposal(
            "Wena tool eka", "e",
            [{"path": "core/wena.py", "content": "x = 1\n"}])
        # Bare allow with two pending asks which, decides nothing.
        self.assertIn("Koi ekada", handle("ow allow karanna"))
        self.assertEqual(len(proposals.pending_proposals()), 2)
        handle("proposal dekama allow karanna")
        self.assertEqual(proposals.pending_proposals(), [])

    def test_pending_list_and_applied_allow_explanations(self):
        # Live bugs 2027-01-02 after Gmail #7/#8 applied:
        # pending list dumped applied/rejected, "ai allow une
        # naththe" only listed, "ow allow karanna" with nothing
        # pending got the generic unknown reply.
        self._make()
        proposals.create_proposal(
            "Wena tool eka", "e",
            [{"path": "core/wena.py", "content": "x = 1\n"}])
        proposals._update(1, status="applied",
                          commit_sha="abcdef123456")
        # Pending list filters: only #2, never applied #1.
        listing = handle("pending proposals monawada")
        self.assertIn("#2 [pending] Wena tool eka", listing)
        self.assertNotIn("#1", listing)
        self.assertNotIn("applied", listing)
        # Why-question explains the allow DID work + applied.
        for phrase in ("ai proposal 1 allow une naththe",
                       "proposal 1 ai allow une naththe"):
            why = handle(phrase)
            self.assertIn("allow wela", why, phrase)
            self.assertIn("apply wela iwarai", why, phrase)
            self.assertIn("abcdef1", why, phrase)
            self.assertNotIn("[applied]", why, phrase)
        # Decide the last pending one, then nothing is pending.
        proposals._update(2, status="applied",
                          commit_sha="1234567abc")
        for phrase in ("pending proposals monawada",
                       "pending proposals balanna",
                       "pending proposal thiyenawada"):
            reply = handle(phrase)
            self.assertIn("Pending proposals mukuth na", reply,
                          phrase)
            self.assertNotIn("#1", reply, phrase)
            self.assertNotIn("[applied]", reply, phrase)
        # Bare why with no proposal word explains latest applied.
        why = handle("ai allow une naththe")
        self.assertIn("Proposal #2", why)
        self.assertIn("apply wela iwarai", why)
        # "Ow allow" with none pending: applied explanation,
        # no generic unknown, no offer to approve again.
        for phrase in ("ow allow karanna", "allow karanna",
                       "proposal okkoma allow karanna",
                       "proposal allow karanna"):
            reply = handle(phrase)
            self.assertIn("Pending proposals mukuth na", reply,
                          phrase)
            self.assertIn("apply wela iwarai", reply, phrase)
            self.assertNotIn("therenne na", reply, phrase)
            self.assertNotIn("<ankaya> allow", reply, phrase)
        self.assertEqual(proposals.pending_proposals(), [])

    def test_gmail_stub_context_honest_no_history_dump(self):
        # Screenshot 2027-01-02 02:45: after "api eka set
        # karaganna" / "full access enawada" / "ow danna", he
        # asked "Ithin kalin hadapu ekenwath thama wadak une
        # nane?" and JARVIS dumped history/proposal/facts
        # instead of admitting Gmail is only a stub.
        item = proposals.create_proposal(
            "Google Gmail API Integration and OAuth2 Setup", "e",
            [{"path": "core/gmail.py", "content": "import os\n"}],
            request="gmail api hadanna")
        proposals._update(item["id"], status="applied",
                          commit_sha="abcdef123456")
        memory.remember("kamathima kama", "kottu")
        for user in ("Ithin api eka oya set karaganna.",
                     "Eka karata passe oyata full access eka "
                     "enawada?", "Ow danna."):
            memory.add_history(user, "(reply)")
        # API set: cannot self-setup, consent + secure env,
        # no secrets in chat, stub truth.
        reply = handle("Ithin api eka oya set karaganna.")
        self.assertIn("thaniyama API eka set karaganna ba", reply)
        self.assertIn("OAuth consent", reply)
        self.assertIn("chat eke password/key ewanna epa", reply)
        self.assertIn("stub", reply)
        self.assertIn("Gmail access mukuth na", reply)
        # Full access: no, scope only, no password/account.
        reply = handle("Eka karata passe oyata full access eka "
                       "enawada?")
        self.assertIn("full access ekak enne na", reply)
        self.assertIn("scope eka witharai", reply)
        self.assertIn("Gmail access mukuth na", reply)
        self.assertNotIn("Api kalin katha kale", reply)
        # "Ow danna" in this context: go-ahead, but honest
        # that JARVIS cannot put/set it up alone.
        reply = handle("Ow danna.")
        self.assertIn("thaniyama API eka set karaganna ba", reply)
        self.assertNotIn("therenne na", reply)
        # The screenshot question itself: admit no work yet,
        # stub only - never a history/proposal/facts dump.
        reply = handle("Ithin kalin hadapu ekenwath thama wadak "
                       "une nane?")
        self.assertIn("aththa ekai", reply)
        self.assertIn("stub", reply)
        self.assertIn("Gmail access mukuth na", reply)
        self.assertIn("OAuth setup", reply)
        for dump in ("Api kalin katha kale", "Code proposals:",
                     "Mathaka thiyagath dewal", "kottu"):
            self.assertNotIn(dump, reply)
        # Explicit Gmail status variants get the same truth.
        for phrase in ("gmail access thiyenawada",
                       "gmail eka thama wada karanne nadda",
                       "mage gmail balanna puluwanda",
                       # Live v2.1: check wordings fell through
                       # to "therenne na" / no OAuth next step.
                       "gmail check karanna",
                       "mage gmail eka check karanna",
                       "gmail eka balala kiyanna",
                       "email balanna", "email check karanna",
                       "gmail open karanna",
                       "oauth setup eka iwara da",
                       "api eka set welada"):
            reply = handle(phrase)
            self.assertIn("Gmail access mukuth na", reply, phrase)
            self.assertIn("OAuth", reply, phrase)
            self.assertNotIn("therenne na", reply, phrase)
            self.assertNotIn("Api kalin katha kale", reply, phrase)
        # A draft request is not hijacked into a Gmail check.
        self.assertNotIn("Gmail access",
                         handle("email ekak draft karanna"))
        # True recall still recalls; bare "ow danna" with no
        # Gmail context is not hijacked into a Gmail answer.
        self.assertIn("mathakai", handle("kalin monada kare"))
        memory.clear_history()
        self.assertNotIn("Gmail", handle("ow danna"))

    def test_stale_save_cannot_resurrect_pending(self):
        # A thread that loaded memory before Approve and saves
        # after must not flip the decision back to pending.
        from core import memory as _memory
        self._make()
        stale = _memory._load()
        handle("proposal 1 allow karanna")
        stale["proposals"][0]["status"] = "pending"
        stale["history"].append(
            {"at": "x", "user": "hi", "jarvis": "hi"})
        _memory._save(stale)
        self.assertEqual(proposals.get_proposal(1)["status"],
                         "approved_awaiting_token")

    def test_muse_style_chat_interface(self):
        # Dulanjan screenshot 2027-01-02: JARVIS interface like
        # Muse's - centered avatar/name/status on top, clean
        # chat (plain JARVIS text, green user bubble), dashed
        # option buttons, pill composer at the bottom.
        html = pathlib.Path("web/index.html").read_text(
            encoding="utf-8")
        for marker in ('class="headCenter"', 'class="avatar"',
                       'id="statusText"', 'id="plusBtn"',
                       'id="quickBar"', 'id="sendBtn"',
                       'placeholder="Message"', "miniAvatar",
                       "setStatus('Hithanawa...')",
                       ".me { background:#5c7a3d;",
                       ".jarvis { background:transparent;",
                       "border:1.5px dashed #4a4a55"):
            self.assertIn(marker, html)
        # Header order: lock | centered avatar/name | voice.
        self.assertLess(html.index('id="lockToggle"'),
                        html.index('class="avatar"'))
        self.assertLess(html.index('class="avatar"'),
                        html.index('id="speak"'))
        # All existing functions remain wired.
        for marker in ('id="lockToggle"', 'id="speak"',
                       'id="mic"', 'id="tokenModal"',
                       '<div id="proposals">'):
            self.assertIn(marker, html)
        # Approvals are a bottom sheet after the composer/nav,
        # not inline in the chat (video 2027-01-02).
        self.assertLess(html.index('id="form"'),
                        html.index('id="bottomNav"'))
        self.assertLess(html.index('id="bottomNav"'),
                        html.index('id="proposals"'))

    def test_cards_never_cover_message_input(self):
        # Dulanjan video 2027-01-02: Approvals history is a
        # Muse-style BOTTOM SHEET, not inline in the chat.
        # Bottom nav icons open it, it slides up over the
        # chat, and dragging the handle down / tapping Chat
        # or the backdrop slides it back down to the chat.
        html = pathlib.Path("web/index.html").read_text(
            encoding="utf-8")
        self.assertIn('<main id="scrollWrap">', html)
        # Chat scroll area holds ONLY the chat.
        chat_area = html[html.index('<main id="scrollWrap">'):
                         html.index('</main>')]
        self.assertIn('id="chat"', chat_area)
        self.assertNotIn('id="proposals"', chat_area)
        self.assertNotIn('Approvals history', chat_area)
        # Sheet: fixed bottom, hidden below, slides up.
        for marker in ('id="cardsWrap"', 'id="sheetBackdrop"',
                       'id="sheetDrag"', 'class="sheetHandle"',
                       "transform:translateY(105%)",
                       "#cardsWrap.open { transform:translateY(0);",
                       "transition:transform .34s",
                       "function openSheet(tab)",
                       "function closeSheet()",
                       "sheetBackdrop.addEventListener('click', "
                       "closeSheet)",
                       "document.getElementById('navChat')"
                       ".addEventListener('click', closeSheet)"):
            self.assertIn(marker, html)
        # Drag handle follows finger, snaps shut past 90px.
        for marker in ("drag.addEventListener('pointerdown'",
                       "drag.addEventListener('pointermove'",
                       "drag.addEventListener('pointerup'",
                       "if (dy > 90) closeSheet()",
                       "touch-action:none"):
            self.assertIn(marker, html)
        # Bottom nav + segmented sheet tabs (Muse style,
        # adapted: Scheduled/Approvals/Profile/Inbox).
        for marker in ('id="bottomNav"', 'id="navChat"',
                       'data-open-tab="scheduled"',
                       'data-open-tab="approvals"',
                       'data-open-tab="inbox"',
                       'data-open-tab="profile"',
                       'id="sheetTabs"',
                       'data-tab="scheduled"',
                       'data-tab="approvals"',
                       'data-tab="profile"',
                       'data-tab="inbox"',
                       'id="panel-scheduled"',
                       'id="panel-approvals"',
                       'id="panel-profile"',
                       'id="panel-inbox"',
                       'id="approvalsBadge"',
                       "function setSheetTab(tab)"):
            self.assertIn(marker, html)
        # Cards go to their tab boxes, never the chat.
        self.assertIn("proposalsBox.appendChild(card.div)", html)
        self.assertIn("scheduledBox.appendChild(card.div)", html)
        self.assertEqual(
            html.count("inboxBox.appendChild(card.div)"), 2)
        self.assertNotIn("chat.appendChild(card.div)", html)
        # New approval slides the sheet up; page-open ones
        # only set the badge.
        self.assertIn("function notePending(loader, keys, tab)",
                      html)
        self.assertIn("if (fresh) openSheet(tab);", html)
        self.assertIn("function refreshBadge()", html)
        # No clipped capped strip, composer/nav never covered
        # by inline cards.
        self.assertNotIn("max-height:min(38dvh,340px)", html)
        self.assertNotIn("#cardsWrap:has(#proposals:empty)", html)
        self.assertIn("form { flex:0 0 auto;", html)
        self.assertIn("scrollWrap.scrollTop = "
                      "scrollWrap.scrollHeight", html)
        self.assertNotIn("proposalsBox.scrollTop", html)
        # Tidy labelled cards, big touch buttons, draft text
        # collapsed, at most 3 document/action cards at once.
        for marker in ('Approvals history', "approvalCard",
                       "approvalIcon", "approvalMeta",
                       "detailsTable", "expandBtn",
                       ".proposal .row button { flex:1 1 130px; "
                       "min-height:50px;"):
            self.assertIn(marker, html)
        self.assertIn("summary.textContent = 'Draft eka balanna'",
                      html)
        self.assertIn("(data.documents || []).slice(-3)", html)
        self.assertIn(".slice(0, 3).forEach(showActionCard)", html)

    def test_security_panel_can_be_closed(self):
        # Dulanjan screenshot 2027-01-02 04:48: security tab
        # opened over the chat with no close option. It must
        # close via X, "Wahanna", backdrop tap and Escape,
        # and when closed never cover/block the chat.
        html = pathlib.Path("web/index.html").read_text(
            encoding="utf-8")
        for marker in ('id="lockBackdrop"',
                       'id="lockClose"',
                       'aria-label="Security panel eka wahanna"',
                       'id="lockCloseBottom">Wahanna</button>',
                       'role="dialog" aria-modal="true"',
                       'aria-label="Security settings"',
                       "function openLockPanel()",
                       "function closeLockPanel()",
                       "document.getElementById('lockClose')",
                       "document.getElementById('lockCloseBottom')",
                       "lockBackdrop.addEventListener('click', "
                       "closeLockPanel)",
                       "lockPanel.setAttribute('inert', '')",
                       "lockPanel.removeAttribute('inert')"):
            self.assertIn(marker, html)
        # Escape closes the panel (not only the sheet), and
        # the sheet Escape handler yields while it is open.
        self.assertIn("!document.getElementById('lockPanel')"
                      ".classList.contains('open')", html)
        self.assertGreaterEqual(html.count("e.key === 'Escape'"), 3)
        # Sheet above composer/nav, capped + scrollable;
        # closed = hidden and click-through.
        panel_css = html[html.index("#lockPanel {"):
                         html.index("#lockPanel.open")]
        for marker in ("position:fixed",
                       "bottom:calc(118px",
                       "max-height:min(66dvh,640px)",
                       "overflow-y:auto",
                       "visibility:hidden",
                       "pointer-events:none"):
            self.assertIn(marker, panel_css)
        self.assertIn("#lockPanel.open { opacity:1; "
                      "visibility:visible;", html)
        self.assertIn("#lockBackdrop.open { opacity:1; "
                      "pointer-events:auto; }", html)
        # Both entry points use the same open/close helpers;
        # no bare class toggle that can strand it open.
        self.assertIn("openLockPanel();\n  });", html)
        self.assertNotIn("lockPanel.classList.toggle('open')",
                         html)
        self.assertNotIn("lockPanel.classList.add('open');\n"
                         "    refreshLockStatus();", html)

    def test_approvals_history_card_style(self):
        # Dulanjan screenshot 2027-01-02 (Approvals history):
        # icon tile, bold title, grey description, allowed/
        # waiting time, chevron expands a details table.
        html = pathlib.Path("web/index.html").read_text(
            encoding="utf-8")
        for marker in ('<div id="cardsLabel">Approvals history</div>',
                       "function approvalCard(opts)",
                       "function approvalMeta(status, created, decided)",
                       "function relTime(stamp)",
                       "'Waiting for approval'", "'Allowed'",
                       "expand.setAttribute('aria-expanded'",
                       "detailsBox.hidden = !open",
                       "className = 'detailsTable'",
                       "Perform this action on your JARVIS code",
                       "Run this job on your Kali computer",
                       "Download this document",
                       "Perform this action for you"):
            self.assertIn(marker, html)
        # Decided history is shown (latest 3 proposals), not
        # only pending; decided time reaches the card.
        self.assertIn(".slice(-3).reverse()", html)
        self.assertIn("approvalMeta(p.status, p.created, p.decided)",
                      html)
        src = pathlib.Path("core/proposals.py").read_text(
            encoding="utf-8")
        self.assertIn('"decided": proposal.get("decided", "")', src)
        # Approve/Reject only on pending cards.
        self.assertIn("if (pending) {", html)

    def test_live_v2_ui_bug_batch(self):
        # Live v2.0: weak nav highlight, sheet/nav tab order
        # mismatch, incomplete ARIA, token-cancel stuck state,
        # and no static version visible in Profile.
        html = pathlib.Path("web/index.html").read_text(
            encoding="utf-8")
        self.assertIn(".navBtn.active { color:#fff; "
                      "background:#232329; }", html)
        self.assertIn("function syncNav(tab)", html)
        self.assertIn("btn.setAttribute('aria-current', 'page')",
                      html)
        nav = html[html.index('id="bottomNav"'):
                   html.index('id="sheetBackdrop"')]
        tabs = html[html.index('id="sheetTabs"'):
                    html.index('id="sheetScroll"')]
        order = ["scheduled", "approvals", "inbox", "profile"]
        self.assertEqual(
            sorted(order, key=lambda t:
                   nav.index('data-open-tab="' + t + '"')), order)
        self.assertEqual(
            sorted(order, key=lambda t:
                   tabs.index('data-tab="' + t + '"')), order)
        panels = html[html.index('id="sheetScroll"'):
                      html.index('id="tokenModal"')]
        self.assertEqual(
            sorted(order, key=lambda t:
                   panels.index('id="panel-' + t + '"')), order)
        for marker in ('aria-label="JARVIS navigation"',
                       'aria-label="JARVIS sections"',
                       'aria-controls="panel-approvals"',
                       'aria-labelledby="tab-approvals"',
                       "btn.setAttribute('aria-selected'",
                       "sheet.setAttribute('aria-label'",
                       'role="button"\n    tabindex="0" '
                       'aria-label="Close sheet"',
                       'aria-hidden="true" inert',
                       "sheet.removeAttribute('inert')",
                       "'Approvals, ' + total + ' pending'"):
            self.assertIn(marker, html)
        # Cancel restores status/focus and decision buttons.
        self.assertIn("setStatus('Online · oyage assistant');\n"
                      "      text.focus();", html)
        self.assertIn("throw new Error('token-cancelled')", html)
        self.assertIn("e.message === 'token-cancelled'", html)
        self.assertIn("approve.disabled = reject.disabled = false;",
                      html)
        self.assertIn("if (e.target.id === 'tokenModal') "
                      "closeTokenModal('');", html)
        # Profile version is visible without sending a chat and
        # is filled from core.version (never a stale hardcode).
        self.assertIn('id="profileVersion">JARVIS '
                      'v__JARVIS_VERSION__', html)
        self.assertIn("__JARVIS_UPDATED__", html)
        server = pathlib.Path("server.py").read_text(
            encoding="utf-8")
        self.assertIn('.replace("__JARVIS_VERSION__", '
                      'version.VERSION)', server)
        self.assertIn('.replace("__JARVIS_UPDATED__", '
                      'version.UPDATED)', server)

    def test_live_v21_unauth_and_pending_heading(self):
        # Live v2.1: without a token the sheet tabs claimed
        # "mukuth na" (nothing loaded yet), and Approvals had
        # no Pending heading. Unauth empty states ask for the
        # token; Pending/History headings always show.
        html = pathlib.Path("web/index.html").read_text(
            encoding="utf-8")
        for marker in (
                '<h3 class="sheetSubhead">Pending approvals</h3>',
                '<h3 class="sheetSubhead">History</h3>',
                "subhead('Pending approvals');",
                "subhead('History');",
                "'Pending approvals mukuth na.'",
                "class=\"secondary tokenPromptBtn\"",
                "Token eka danna — token eka nathuwa mewa "
                "balanna ba.",
                "document.querySelectorAll('.tokenPromptBtn')",
                "sessionStorage.removeItem('jarvis_token');",
                "refreshEmptyStates();"):
            self.assertIn(marker, html)
        self.assertEqual(html.count("tokenPromptBtn"), 6)

    def test_jarvis_bubbles_render_safe_markdown(self):
        # Brain replies use **bold**, lists and `code`; bubbles
        # showed the marks literally. JARVIS bubbles render a
        # safe mini-markdown (HTML escaped first, so reply markup
        # stays inert); Dulanjan's own bubbles stay plain text.
        import shutil
        import subprocess
        html = pathlib.Path("web/index.html").read_text(
            encoding="utf-8")
        self.assertIn(
            "if (cls === 'jarvis') div.innerHTML = "
            "renderMarkdown(msg);", html)
        self.assertIn("else div.textContent = msg;", html)
        node = shutil.which("node")
        if not node:
            self.skipTest("node not available to run the JS")
        script = html.split("/* markdown:start */")[1] \
                     .split("/* markdown:end */")[0]
        cases = [
            "**Gym Plan** hari",
            "Steps:\n- **Photo** danna\n- balanna\n\n"
            "1. ekak\n2. dekak",
            "`welawa kiyada` kiyanna, `**not bold**`",
            "```python\nprint('<b>**x**</b>')\n```",
            "<script>alert(1)</script> "
            "**<img src=x onerror=alert(1)>**",
            "## Title\n- [ ] task\n- [x] done",
            "2 ** 3 saha **unclosed",
        ]
        harness = (script + "\nconst cases = " +
                   json.dumps(cases) +
                   ";\nconsole.log(JSON.stringify("
                   "cases.map(renderMarkdown)));\n")
        out = subprocess.run([node, "-e", harness],
                             capture_output=True, text=True,
                             timeout=30, check=True)
        bold, lists, code, fenced, xss, heading, stray = \
            json.loads(out.stdout)
        self.assertEqual(bold, "<strong>Gym Plan</strong> hari")
        self.assertIn("<ul><li><strong>Photo</strong> danna</li>"
                      "<li>balanna</li></ul>", lists)
        self.assertIn("<ol><li>ekak</li><li>dekak</li></ol>",
                      lists)
        self.assertIn("<code>welawa kiyada</code>", code)
        # Code spans protect their contents from bold rendering.
        self.assertIn("<code>**not bold**</code>", code)
        self.assertNotIn("<strong>", code)
        self.assertIn("<pre><code>print(&#39;&lt;b&gt;**x**"
                      "&lt;/b&gt;&#39;)</code></pre>", fenced)
        # Escaped first: no live markup from the reply survives.
        self.assertNotIn("<script>", xss)
        self.assertNotIn("<img", xss)
        self.assertIn("&lt;script&gt;", xss)
        self.assertIn("<strong>&lt;img src=x "
                      "onerror=alert(1)&gt;</strong>", xss)
        self.assertIn('<strong class="mdHeading">Title</strong>',
                      heading)
        self.assertIn("<li>☐ task</li>", heading)
        self.assertIn("<li>☑ done</li>", heading)
        # Stray/spaced or unclosed ** stays literal.
        self.assertEqual(stray, "2 ** 3 saha **unclosed")

    def test_token_entry_is_in_page_modal_not_js_dialog(self):
        # Browsers auto-cancel the JS dialog and phone takeover
        # was hard for Dulanjan; token entry is a paste-friendly
        # in-page password modal that retries the pending command.
        html = pathlib.Path("web/index.html").read_text(
            encoding="utf-8")
        self.assertNotIn("prompt(", html)
        self.assertIn('id="tokenModal"', html)
        self.assertIn('type="password" id="tokenInput"', html)
        self.assertIn('id="tokenOk"', html)
        self.assertIn('id="tokenCancel"', html)
        self.assertIn("Oyage JARVIS token eka danna", html)
        self.assertIn("function askToken()", html)
        # Same storage key as before, pending command retried.
        self.assertIn("sessionStorage.setItem('jarvis_token', token)",
                      html)
        self.assertGreaterEqual(html.count("await askToken()"), 4)

    def test_approve_with_token_commits_to_github(self):
        self._make()
        handle("proposal 1 allow karanna")  # awaiting token first
        os.environ["JARVIS_GITHUB_TOKEN"] = "test-gh-token"
        calls = []

        def fake_github(request, timeout=None):
            url, method = request.full_url, request.get_method()
            calls.append((method, url,
                          request.headers.get("Authorization")))
            if url.endswith("/git/ref/heads/main") and \
                    method == "GET":
                return _FakeApiResponse(
                    {"object": {"sha": "prev1234567"}})
            if "/git/commits/prev" in url:
                return _FakeApiResponse({"tree": {"sha": "tree1"}})
            if url.endswith("/git/blobs"):
                return _FakeApiResponse({"sha": "blob1"})
            if url.endswith("/git/trees"):
                body = json.loads(request.data.decode("utf-8"))
                self.assertEqual(body["base_tree"], "tree1")
                self.assertEqual(body["tree"][0]["path"],
                                 "core/photo.py")
                return _FakeApiResponse({"sha": "tree2"})
            if url.endswith("/git/commits"):
                body = json.loads(request.data.decode("utf-8"))
                self.assertEqual(body["parents"], ["prev1234567"])
                self.assertIn("Approved by Dulanjan", body["message"])
                return _FakeApiResponse({"sha": "newcommit123"})
            if method == "PATCH":
                return _FakeApiResponse({"object": {"sha": "x"}})
            raise AssertionError("unexpected " + method + " " + url)

        with mock.patch("core.proposals.urllib.request.urlopen",
                        side_effect=fake_github):
            reply = handle("proposal 1 allow karanna")
        self.assertIn("apply kala", reply)
        self.assertIn("newcomm", reply)  # short SHA shown
        self.assertIn("rollback", reply)
        saved = proposals.get_proposal(1)
        self.assertEqual(saved["status"], "applied")
        self.assertEqual(saved["commit_sha"], "newcommit123")
        self.assertEqual(saved["previous_sha"], "prev1234567")
        self.assertTrue(all(
            auth == "Bearer test-gh-token"
            for _, _, auth in calls))
        self.assertTrue(all(
            "dulanjanahansa04/jarvis-ai-assistant" in url
            for _, url, _ in calls))

    def test_reject_flow_and_chat_commands(self):
        self._make()
        reply = handle("proposal 1 epa")
        self.assertIn("reject kala", reply)
        self.assertEqual(proposals.get_proposal(1)["status"],
                         "rejected")
        self.assertEqual(proposals.pending_proposals(), [])
        self.assertIn("proposal ekak na",
                      handle("proposal 99 allow karanna"))

    def test_feature_request_generates_pending_proposal(self):
        os.environ["JARVIS_MODEL"] = "api"
        os.environ["JARVIS_API_KEY"] = "test-key-not-real"
        model._cache.clear()
        brain_reply = json.dumps({
            "title": "Photo hadana tool eka",
            "explanation": "Photo ekak hadanna puluwan wenawa.",
            "risks": "Free limit thiyenawa.",
            "files": [{"path": "core/photo.py",
                       "content": '"""Photo."""\n'}],
        })
        captured = {}

        def fake_urlopen(request, timeout=None):
            captured["payload"] = json.loads(
                request.data.decode("utf-8"))
            return _FakeApiResponse(
                {"choices": [{"message": {"content": brain_reply}}]})

        with mock.patch("core.models.api.urllib.request.urlopen",
                        side_effect=fake_urlopen):
            reply = handle("photo tool ekak add karanna")
        self.assertIn("Proposal #1 haduwa", reply)
        self.assertIn("mukuth apply kale na", reply)
        saved = proposals.get_proposal(1)
        self.assertEqual(saved["status"], "pending")
        self.assertEqual(saved["request"],
                         "photo tool ekak add karanna")
        system = captured["payload"]["messages"][0]["content"]
        self.assertIn("ONLY one JSON object", system)
        self.assertIn("NEVER core/proposals.py", system)
        self.assertEqual(captured["payload"]["max_tokens"], 4000)

    def test_wifi_tool_phrase_creates_real_proposal_2(self):
        # Screenshot 2026-12-26: "Ow wifi tool eka hadanna" was not
        # recognised, Gemini invented "Proposal #2" that was never
        # stored, then approve said no such proposal.
        os.environ["JARVIS_MODEL"] = "api"
        os.environ["JARVIS_API_KEY"] = "test-key-not-real"
        model._cache.clear()
        self._make("Photo tool eka")
        brain_reply = json.dumps({
            "title": "Wi-Fi scanner tool eka",
            "explanation": "Wi-Fi devices balanna puluwan.",
            "risks": "Cloud eken local network ba.",
            "files": [{"path": "core/wifi.py",
                       "content": '"""Wi-Fi."""\n'}],
        })
        with mock.patch(
                "core.models.api.urllib.request.urlopen",
                return_value=_FakeApiResponse(
                    {"choices": [{"message":
                                  {"content": brain_reply}}]})):
            reply = handle("Ow wifi tool eka hadanna")
        self.assertIn("Proposal #2 haduwa", reply)
        self.assertEqual(proposals.get_proposal(2)["status"],
                         "pending")
        reply = handle("Proposal 2 allow karanna.")
        self.assertIn("approve kala", reply)
        self.assertEqual(proposals.get_proposal(2)["status"],
                         "approved_awaiting_token")

    def _brain_replies(self, replies):
        """Mock the API brain returning `replies` in order."""
        os.environ["JARVIS_MODEL"] = "api"
        os.environ["JARVIS_API_KEY"] = "test-key-not-real"
        model._cache.clear()
        payloads = []
        queue = list(replies)

        def fake_urlopen(request, timeout=None):
            payloads.append(json.loads(
                request.data.decode("utf-8")))
            return _FakeApiResponse(
                {"choices": [{"message":
                              {"content": queue.pop(0)}}]})

        patcher = mock.patch(
            "core.models.api.urllib.request.urlopen",
            side_effect=fake_urlopen)
        patcher.start()
        self.addCleanup(patcher.stop)
        return payloads

    @staticmethod
    def _wifi_json(content='"""Wi-Fi."""\n'):
        return json.dumps({
            "title": "Wi-Fi tool eka",
            "explanation": "Wi-Fi balanna puluwan.",
            "risks": "Cloud limit.",
            "files": [{"path": "core/wifi.py",
                       "content": content}],
        })

    def test_proposal_fenced_json_reply(self):
        # Live bug 2026-12-26: fenced reply -> "kiyawanna bari".
        self._brain_replies(
            ["```json\n" + self._wifi_json() + "\n```"])
        reply = handle("wifi tool eka hadanna")
        self.assertIn("Proposal #1 haduwa", reply)
        self.assertEqual(proposals.get_proposal(1)["status"],
                         "pending")

    def test_proposal_prose_wrapped_json_trailing_commas(self):
        body = ('Here is the proposal you asked for:\n'
                '{"title": "Wi-Fi tool eka", '
                '"explanation": "Wi-Fi balanna puluwan.", '
                '"risks": "Cloud limit.", '
                '"files": [{"path": "core/wifi.py", '
                '"content": "\\"\\"\\"Wi-Fi.\\"\\"\\"\\n",},],}'
                '\nHope this helps, Dulanjan!')
        self._brain_replies([body])
        reply = handle("wifi tool eka hadanna")
        self.assertIn("Proposal #1 haduwa", reply)
        self.assertEqual(
            proposals.get_proposal(1)["files"][0]["path"],
            "core/wifi.py")

    def test_proposal_fenced_python_content_stripped(self):
        # Live bug 2026-12-26 retry: content arrived as
        # ```python ... ``` -> "syntax waradi (line 1)".
        fenced = '```python\n"""Wi-Fi."""\n\n\ndef scan():\n' \
                 '    return []\n```'
        self._brain_replies([self._wifi_json(fenced)])
        reply = handle("wifi tool eka hadanna")
        self.assertIn("Proposal #1 haduwa", reply)
        stored = proposals.get_proposal(1)["files"][0]["content"]
        self.assertNotIn("```", stored)
        compile(stored, "core/wifi.py", "exec")

    def test_proposal_bad_first_reply_retried_once(self):
        payloads = self._brain_replies([
            self._wifi_json("def broken(:\n"),  # syntax error
            self._wifi_json(),                   # corrected
        ])
        reply = handle("wifi tool eka hadanna")
        self.assertIn("Proposal #1 haduwa", reply)
        self.assertEqual(len(payloads), 2)
        retry = payloads[1]["messages"][-1]["content"]
        # Exact error + strict format reminder sent back.
        self.assertIn("core/wifi.py eke Python syntax waradi "
                      "(line 1)", retry)
        self.assertIn("ONLY one JSON object", retry)
        self.assertIn("no markdown fences anywhere", retry)
        self.assertEqual(len(proposals.all_proposals()), 1)

    def test_proposal_content_format_variants(self):
        # Live 2026-12-26: still syntax line 1 after retry.
        variants = [
            "\ufeff  ```python\nimport os\nx = 1\n```",
            "```python\nimport os\nx = 1\n",  # no closing fence
            r"import os\n\ndef scan():\n    return []\n",
            "Here is core/wifi.py:\n```python\nimport os\n"
            "x = 1\n```\nHope this helps!",
            "This scans wifi devices.\nimport socket\nx = 1\n",
            "~~~python\n# wifi\nx = 1\n~~~",
        ]
        for content in variants:
            cleaned = proposals.validate_files(
                [{"path": "core/wifi.py", "content": content}])
            compile(cleaned[0]["content"], "core/wifi.py", "exec")
            self.assertNotIn("```", cleaned[0]["content"])

    def test_proposal_two_retries_then_success(self):
        payloads = self._brain_replies([
            self._wifi_json("def broken(:\n"),
            self._wifi_json("class Broken(:\n"),
            self._wifi_json(),
        ])
        reply = handle("wifi tool eka hadanna")
        self.assertIn("Proposal #1 haduwa", reply)
        self.assertEqual(len(payloads), 3)

    def test_legacy_offset_ids_approvable_by_shown_number(self):
        self._make("Ekak")
        self._make("Dekak")
        data = memory._load()
        data["proposals"][0]["id"] = 41
        data["proposals"][1]["id"] = 42
        memory._save(data)
        reply = handle("Proposal 2 allow karanna.")
        self.assertIn("approve kala", reply)
        self.assertEqual(proposals.get_proposal(42)["status"],
                         "approved_awaiting_token")

    def test_feature_request_without_api_explains(self):
        reply = handle("photo tool ekak add karanna")
        self.assertIn("Proposal eka hadanna bari una", reply)
        self.assertIn("API brain", reply)
        self.assertEqual(proposals.all_proposals(), [])

    def test_server_proposal_endpoints_require_token(self):
        import server as server_module
        self._make()
        os.environ["JARVIS_TOKEN"] = "test-token-123"
        httpd = server_module.make_server("127.0.0.1", 0)
        port = httpd.server_address[1]
        thread = threading.Thread(target=httpd.serve_forever,
                                  daemon=True)
        thread.start()
        self.addCleanup(httpd.shutdown)
        self.addCleanup(lambda: os.environ.pop("JARVIS_TOKEN", None))

        def call(path, method="GET", token=None):
            headers = {}
            if token:
                headers["Authorization"] = "Bearer " + token
            request = urllib.request.Request(
                "http://127.0.0.1:%d%s" % (port, path),
                data=b"{}" if method == "POST" else None,
                headers=headers, method=method)
            try:
                with urllib.request.urlopen(request,
                                            timeout=5) as response:
                    return response.status, json.loads(
                        response.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                return exc.code, json.loads(
                    exc.read().decode("utf-8"))

        status, _ = call("/api/proposals")
        self.assertEqual(status, 401)
        status, data = call("/api/proposals", token="test-token-123")
        self.assertEqual(status, 200)
        self.assertEqual(data["proposals"][0]["status"], "pending")
        self.assertEqual(data["proposals"][0]["files"][0]["path"],
                         "core/photo.py")
        status, _ = call("/api/proposals/1/reject", method="POST")
        self.assertEqual(status, 401)
        status, data = call("/api/proposals/1/reject", method="POST",
                            token="test-token-123")
        self.assertEqual(status, 200)
        self.assertEqual(data["proposal"]["status"], "rejected")
        self.assertIn("reject kala", data["reply"])


class TestHistoryResume(unittest.TestCase):
    """'Kalin karapu eka nawatha patanganna' resumes the last topic.

    Screenshot 2026-12-26: Dulanjan said "Kalin kathakarapu eke
    thiyenne eka nawatha patanganna." and JARVIS asked what to do /
    suggested a Wi-Fi tool instead of recalling the previous topic.
    Permanent history must be used, never guessed around.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="jarvis-resume-test-")
        env = mock.patch.dict(os.environ, {
            "JARVIS_DATA_DIR": self.tmp,
            "JARVIS_SEARCH": "off",
            "DATABASE_URL": "",
        })
        env.start()
        self.addCleanup(env.stop)
        for key in ("JARVIS_MODEL", "JARVIS_API_KEY",
                    "JARVIS_GITHUB_TOKEN", "JARVIS_GITHUB_REPO"):
            os.environ.pop(key, None)
        model._cache.clear()
        self.addCleanup(model._cache.clear)

    def test_exact_phrase_resumes_wifi_feature_as_real_proposal(self):
        os.environ["JARVIS_MODEL"] = "api"
        os.environ["JARVIS_API_KEY"] = "test-key-not-real"
        model._cache.clear()
        memory.add_history("Ow wifi tool eka hadanna",
                           "Hari, Proposal #2 haduwa.")
        memory.add_history("Proposal 2 allow karanna.",
                           "E ankaye proposal ekak na.")
        brain_reply = json.dumps({
            "title": "Wi-Fi scanner tool eka",
            "explanation": "Wi-Fi devices balanna puluwan.",
            "risks": "Cloud eken local network ba.",
            "files": [{"path": "core/wifi.py",
                       "content": '"""Wi-Fi."""\n'}],
        })
        with mock.patch(
                "core.models.api.urllib.request.urlopen",
                return_value=_FakeApiResponse(
                    {"choices": [{"message":
                                  {"content": brain_reply}}]})):
            reply = handle(
                "Kalin kathakarapu eke thiyenne eka nawatha "
                "patanganna.")
        # Recalls the specific previous topic, does not ask what.
        self.assertIn("mathakai", reply)
        self.assertIn("Ow wifi tool eka hadanna", reply)
        self.assertNotIn("mokakda karanna one", reply.lower())
        # And continues it for real: a stored pending proposal.
        self.assertIn("Proposal #1 haduwa", reply)
        self.assertEqual(proposals.get_proposal(1)["status"],
                         "pending")

    def test_resume_feature_with_pending_proposal_no_duplicate(self):
        proposals.create_proposal(
            "Photo tool eka", "Photo hadanna puluwan tool ekak.",
            [{"path": "core/photo.py", "content": '"""Photo."""\n'}],
            risks="Internet one.",
            request="photo tool ekak add karanna")
        memory.add_history("photo tool ekak add karanna",
                           "Proposal #1 haduwa.")
        reply = handle("kalin karapu eka apahu patanganna")
        self.assertIn("photo tool ekak add karanna", reply)
        self.assertIn("Proposal #1", reply)
        self.assertIn("pending", reply)
        self.assertEqual(len(proposals.all_proposals()), 1)

    def test_resume_conversation_topic_offline_and_sinhala(self):
        memory.add_history(
            "mata gym plan ekak hadanna",
            "Hari, sathiyata dawas 3k plan ekak haduwa.")
        memory.add_history("hari", "Hari.")
        reply = handle("apahu patanganna")
        self.assertIn("mata gym plan ekak hadanna", reply)
        self.assertIn("dawas 3k plan ekak", reply)
        reply = handle("කලින් කරපු එක නැවත පටන් ගන්න")
        self.assertIn("මතකයි", reply)
        self.assertIn("mata gym plan ekak hadanna", reply)

    def test_resume_without_history_is_honest(self):
        memory.add_history("hari", "Hari.")
        reply = handle("kalin karapu eka nawatha patanganna")
        self.assertIn("history eke na thama", reply)

    def test_recall_question_not_hijacked_by_resume(self):
        memory.add_history("mata gym plan ekak hadanna", "Hari.")
        reply = handle("api kalin katha kale mokakda?")
        self.assertIn("Api kalin katha kale", reply)
        self.assertIn("gym plan", reply)

    def test_system_prompt_has_history_rule(self):
        prompt = language.system_prompt(language.SINGLISH)
        self.assertIn("HISTORY RULE", prompt)
        self.assertIn("kalin karapu eka nawatha patanganna", prompt)
        self.assertIn("Never ask what to do", prompt)


class TestFastRecallAndDelay(unittest.TestCase):
    """2026-12-26: reply delay + 'kalin monada kare' recall."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="jarvis-fast-test-")
        env = mock.patch.dict(os.environ, {
            "JARVIS_DATA_DIR": self.tmp, "JARVIS_SEARCH": "off"})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("DATABASE_URL", None)
        model._cache.clear()

    def tearDown(self):
        for key in ("JARVIS_MODEL", "JARVIS_API_KEY",
                    "JARVIS_API_BASE", "JARVIS_API_MODEL"):
            os.environ.pop(key, None)
        model._cache.clear()

    def test_recall_exact_phrases_instant_no_api(self):
        memory.add_history("wifi tool eka hadanna",
                           "Proposal eka haduwa.")
        memory.add_history("mata gym plan ekak hadanna", "Hari.")
        memory.remember("nama", "Dulanjan")
        proposals.create_proposal(
            "Wi-Fi tool", "wifi devices pennanawa",
            [{"path": "core/wifi.py", "content": "x = 1\n"}],
            request="wifi tool eka hadanna")
        # Even with the API brain on, recall must not call it.
        os.environ.update({
            "JARVIS_MODEL": "api", "JARVIS_API_KEY": "fake-key",
            "JARVIS_API_BASE":
                "https://generativelanguage.googleapis.com/v1beta/openai/",
            "JARVIS_API_MODEL": "gemini-3.5-flash-lite"})
        model._cache.clear()
        with mock.patch("core.models.api.urllib.request.urlopen") as net:
            for phrase in ("kalin monada kare?",
                           "kalin monada katha kare?",
                           "mathakada kalin monada kare?",
                           "anthimata monada kare?",
                           "කලින් මොනවද කළේ?"):
                reply = handle(phrase)
                self.assertIn("wifi tool eka hadanna", reply, phrase)
                self.assertIn("gym plan", reply, phrase)
        net.assert_not_called()
        reply = handle("kalin monada kare?")
        self.assertIn("mathakai", reply)
        self.assertIn("Wi-Fi tool", reply)      # proposals included
        self.assertIn("pending", reply)
        self.assertIn("nama=Dulanjan", reply)   # facts included
        self.assertRegex(reply, r"\d{4}-\d{2}-\d{2}")  # dates

    def test_gemini_chat_minimal_thinking_trimmed_context(self):
        for i in range(15):
            memory.add_history("prashnaya %d " % i + "x" * 400,
                               "uththare %d " % i + "y" * 400)
        os.environ.update({
            "JARVIS_MODEL": "api", "JARVIS_API_KEY": "fake-key",
            "JARVIS_API_BASE":
                "https://generativelanguage.googleapis.com/v1beta/openai/",
            "JARVIS_API_MODEL": "gemini-3.5-flash-lite"})
        model._cache.clear()
        captured = {}

        def fake_urlopen(request, timeout=None):
            captured["payload"] = json.loads(
                request.data.decode("utf-8"))
            return _FakeApiResponse({"choices": [{"message": {
                "content": "Hari."}}]})

        with mock.patch("core.models.api.urllib.request.urlopen",
                        side_effect=fake_urlopen):
            self.assertEqual(handle("mata idea ekak kiyanna"), "Hari.")
        payload = captured["payload"]
        self.assertEqual(payload["reasoning_effort"], "minimal")
        self.assertEqual(payload["max_tokens"], 500)
        # system + 10 turns x2 + question, each side <=300 chars
        self.assertLessEqual(len(payload["messages"]), 22)
        for message in payload["messages"][1:-1]:
            self.assertLessEqual(len(message["content"]), 300)

    def test_proposal_context_relevant_and_small(self):
        wifi = proposals._codebase_context("wifi tool eka hadanna")
        self.assertLess(len(wifi), 12000)  # was ~46k with index.html
        self.assertNotIn("=== web/index.html", wifi)
        self.assertIn("core/commands.py (excerpt)", wifi)
        photo = proposals._codebase_context("photo tool ekak add karanna")
        self.assertIn("=== web/index.html", photo)
        self.assertLess(len(photo), 24000)

    def test_memory_cache_avoids_repeat_db_loads(self):
        os.environ["DATABASE_URL"] = "postgresql://u:p@host/db"
        self.addCleanup(os.environ.pop, "DATABASE_URL", None)
        memory._cache.update(key=None, data=None, at=0.0)
        with mock.patch.object(
                memory, "_db_load",
                return_value=memory._empty()) as load:
            for _ in range(5):
                memory.all_facts()
                memory.all_history()
            self.assertEqual(load.call_count, 1)
        memory._cache.update(key=None, data=None, at=0.0)

    def test_db_connection_shared_across_load_save(self):
        # Fresh connection per load/save = seconds of delay.
        os.environ["DATABASE_URL"] = "postgresql://u:p@host/db"
        self.addCleanup(os.environ.pop, "DATABASE_URL", None)
        fake = mock.MagicMock()
        fake.closed = False
        fake.execute.return_value.fetchone.return_value = None
        memory._drop_conn()
        self.addCleanup(memory._drop_conn)
        with mock.patch.dict("sys.modules",
                             {"psycopg": mock.MagicMock(
                                 connect=mock.MagicMock(
                                     return_value=fake))}) as mods:
            memory._db_load()
            memory._db_save(memory._empty())
            memory._db_load()
            self.assertEqual(mods["psycopg"].connect.call_count, 1)
            creates = [c for c in fake.execute.call_args_list
                       if "CREATE TABLE" in str(c)]
            self.assertEqual(len(creates), 1)


class TestProposalStatusFollowups(unittest.TestCase):
    """Screenshot phrases after Proposal #2 applied (2026-12-26).

    Gemini claimed the card was still waiting, re-approved an
    applied proposal, and answered clock time to an elapsed-time
    question. Follow-ups must answer locally from real status.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="jarvis-status-test-")
        env = mock.patch.dict(os.environ, {
            "JARVIS_DATA_DIR": self.tmp, "JARVIS_SEARCH": "off"})
        env.start(); self.addCleanup(env.stop)
        os.environ.pop("DATABASE_URL", None)
        for key in ("JARVIS_MODEL", "JARVIS_API_KEY"):
            os.environ.pop(key, None)
        model._cache.clear(); self.addCleanup(model._cache.clear)
        proposals.create_proposal(
            "WiFi tool eka", "WiFi details balanna.",
            [{"path": "core/wifi.py",
              "content": "# WiFi tool\n\n\ndef status():\n"
                         "    return 'ok'\n"}],
            request="wifi tool eka hadanna")
        proposals._update(1, status="applied",
                          commit_sha="fd5a93f7a2bc4e71ddba808a294167b3748a99fc")
        # second proposal so latest is #2 like the screenshot
        proposals.create_proposal(
            "WiFi tool eka", "WiFi details balanna.",
            [{"path": "core/wifi.py",
              "content": "# WiFi tool\n\n\ndef status():\n"
                         "    return 'ok'\n"}],
            request="wifi tool eka hadanna")
        proposals._update(2, status="applied",
                          commit_sha="fd5a93f7a2bc4e71ddba808a294167b3748a99fc")
        memory.add_history("wifi tool eka hadanna", "Proposal #2 haduwa")

    def test_exact_screenshot_phrases(self):
        for phrase in (
                "Eka iwara unama oba mata eya penwanawada?",
                "Ko thama nadda?",
                "Ai dan mama allow kare?"):
            reply = handle(phrase)
            self.assertIn("Proposal #2", reply, phrase)
            self.assertIn("apply wela iwarai", reply, phrase)
            self.assertIn("fd5a93f", reply, phrase)
            self.assertIn("card ekak na", reply, phrase)
            self.assertNotIn("approve una", reply, phrase)

    def test_elapsed_not_clock_time(self):
        reply = handle(
            "Hari karanna dan kochchara welawada mama oyata eka kiyala?")
        self.assertIn("apply wela iwarai", reply)
        self.assertIn("gi hin".replace(" ", ""), reply.replace(" ", ""))
        self.assertNotIn("Dan welawa Dubai", reply)

    def test_wifi_command_wired(self):
        with mock.patch("core.wifi.status", return_value="TestNet"):
            reply = handle("wifi")
        self.assertIn("TestNet", reply)
        self.assertIn("server", reply)

    def test_prompt_status_rule(self):
        prompt = language.system_prompt("singlish")
        self.assertIn("PROPOSAL STATUS RULE", prompt)
        self.assertIn("NO approval card", prompt)


class TestStage1Tools(unittest.TestCase):
    """Stage 1: Gemini brain gets real tools (mocked API).

    Weather question -> get_weather (local + tool); remember -> fact saved;
    feature wish -> create_proposal PENDING only. No tool may
    publish/send/delete/approve.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="jarvis-tools-test-")
        env = mock.patch.dict(os.environ, {
            "JARVIS_DATA_DIR": self.tmp,
            "JARVIS_SEARCH": "off",
            "DATABASE_URL": "",
            "JARVIS_MODEL": "api",
            "JARVIS_API_KEY": "test-key-not-real",
            "JARVIS_API_BASE":
                "https://generativelanguage.googleapis.com"
                "/v1beta/openai/",
            "JARVIS_API_MODEL": "gemini-3.5-flash-lite",
        })
        env.start()
        self.addCleanup(env.stop)
        model._cache.clear()
        self.addCleanup(model._cache.clear)
        self.payloads = []

    def _run_api(self, responses):
        """Mock urlopen returning `responses` (message dicts)."""
        queue = list(responses)

        def fake_urlopen(request, timeout=None):
            self.payloads.append(
                json.loads(request.data.decode("utf-8")))
            return _FakeApiResponse(
                {"choices": [{"message": queue.pop(0)}]})

        return mock.patch(
            "core.models.api.urllib.request.urlopen",
            side_effect=fake_urlopen)

    @staticmethod
    def _tool_call(name, arguments, call_id="call_1"):
        return {"role": "assistant", "content": None,
                "tool_calls": [{
                    "id": call_id, "type": "function",
                    "function": {"name": name,
                                 "arguments": json.dumps(arguments)}}]}

    _FAKE_WEATHER = {
        "city": "Dubai", "country": "United Arab Emirates",
        "temperature_c": 38.2, "feels_like_c": 40.1,
        "humidity_percent": 30, "wind_kmh": 12.0,
        "condition": "ahasa pahadili", "weather_code": 0,
        "high_c": 41.0, "low_c": 29.0,
        "rain_chance_percent": 0, "source": "Open-Meteo"}

    def test_weather_exact_phrase_local_intent(self):
        # Live bug: generic search found no weather. The exact
        # phrase must answer locally from Open-Meteo, with no
        # API/search call at all.
        with mock.patch("core.weather.get_weather_detailed",
                        return_value=(dict(self._FAKE_WEATHER), "")) \
                as weather_mock, \
                mock.patch("core.tools.internet_search") \
                as search_mock:
            reply = handle("Dubai wala ada weather eka kohomada?")
        weather_mock.assert_called_once_with(
                "Dubai", tomorrow=False)
        search_mock.assert_not_called()
        self.assertEqual(self.payloads, [])  # brain not needed
        self.assertIn("Dubai", reply)
        self.assertIn("38°C", reply)
        self.assertIn("ahasa pahadili", reply)
        self.assertNotIn("hoyaganna bari", reply)

    def test_weather_failure_is_honest(self):
        detail = ("Open-Meteo: URLError timed out; "
                  "wttr.in: URLError timed out")
        with mock.patch("core.weather.get_weather_detailed",
                        return_value=(None, detail)):
            reply = handle("Dubai wala ada weather eka kohomada?")
        self.assertIn("hoyaganna bari una", reply)
        # Error reason rides in the reply so a live failure can
        # be diagnosed from the screenshot alone.
        self.assertIn("Hethuwa:", reply)
        self.assertIn("Open-Meteo: URLError timed out", reply)
        self.assertIn("wttr.in", reply)

    def test_get_weather_tool_for_brain(self):
        # The brain also gets get_weather as a real tool.
        with mock.patch("core.weather.get_weather_detailed",
                        return_value=(dict(self._FAKE_WEATHER), "")) \
                as weather_mock, \
                self._run_api([
                    self._tool_call("get_weather",
                                    {"city": "Dubai"}),
                    {"role": "assistant",
                     "content": "Ada Dubai wala 38°C, clear sky."},
                ]):
            reply = handle("Mata ada dawas gana wistharayak "
                           "kiyanna puluwanda?")
        self.assertIn("38°C", reply)
        weather_mock.assert_called_once_with(
                "Dubai", tomorrow=False)
        names = [t["function"]["name"]
                 for t in self.payloads[0]["tools"]]
        self.assertIn("get_weather", names)
        tool_msgs = [m for m in self.payloads[1]["messages"]
                     if m.get("role") == "tool"]
        result = json.loads(tool_msgs[0]["content"])
        self.assertTrue(result["found"])
        self.assertEqual(result["temperature_c"], 38.2)
        self.assertEqual(tool_msgs[0]["tool_call_id"], "call_1")
        # Direct execute + honest failure shape.
        with mock.patch("core.weather.get_weather_detailed",
                        return_value=(None, "Open-Meteo: boom")):
            failed = json.loads(tools.execute_tool(
                "get_weather", {"city": "Nowhere"}))
        self.assertFalse(failed["found"])
        self.assertEqual(failed["error_detail"], "Open-Meteo: boom")

    def test_open_meteo_parsing_mocked(self):
        # Dubai is a known city: hardcoded coords, so exactly
        # ONE fetch (forecast) and NO geocoding round-trip.
        forecast = {"current": {"temperature_2m": 38.2,
                                "relative_humidity_2m": 30,
                                "apparent_temperature": 40.1,
                                "is_day": 1, "weather_code": 0,
                                "wind_speed_10m": 12.0},
                    "daily": {"weather_code": [0],
                              "temperature_2m_max": [41.0],
                              "temperature_2m_min": [29.0],
                              "precipitation_probability_max": [0]}}
        with mock.patch.dict(os.environ,
                             {"JARVIS_SEARCH": "on"}), \
                mock.patch("core.weather._fetch_json",
                           return_value=forecast) as fetch_mock:
            result = weather.get_weather("Dubai")
        self.assertEqual(result["city"], "Dubai")
        self.assertEqual(result["country"],
                         "United Arab Emirates")
        self.assertEqual(result["temperature_c"], 38.2)
        self.assertEqual(result["condition"], "clear sky")
        self.assertEqual(result["high_c"], 41.0)
        self.assertEqual(result["source"], "Open-Meteo")
        urls = [call[0][0] for call in fetch_mock.call_args_list]
        self.assertEqual(len(urls), 1)  # geocoding skipped
        self.assertIn("api.open-meteo.com", urls[0])
        self.assertIn("latitude=25.276987", urls[0])
        # Unknown city: geocoding finds nothing, wttr.in also
        # fails -> honest None with BOTH reasons in the detail.
        with mock.patch.dict(os.environ,
                             {"JARVIS_SEARCH": "on"}), \
                mock.patch("core.weather._fetch_json",
                           side_effect=[{"results": []},
                                        OSError("blocked")]):
            result, detail = weather.get_weather_detailed(
                "Nowhere")
        self.assertIsNone(result)
        self.assertIn("Open-Meteo:", detail)
        self.assertIn("city not found", detail)
        self.assertIn("wttr.in: OSError blocked", detail)
        self.assertEqual(weather.last_error(), detail)
        with mock.patch.dict(os.environ,
                             {"JARVIS_SEARCH": "off"}):
            self.assertIsNone(weather.get_weather("Dubai"))

    def test_wttr_fallback_when_open_meteo_fails(self):
        # Live Render failure: Open-Meteo unreachable there even
        # though it answers elsewhere. wttr.in format=j1 must
        # take over and produce the same plain dict shape.
        wttr = {
            "current_condition": [{
                "temp_C": "17", "FeelsLikeC": "15",
                "humidity": "48", "windspeedKmph": "7",
                "weatherCode": "113",
                "weatherDesc": [{"value": "Clear "}]}],
            "nearest_area": [{
                "areaName": [{"value": "Dubai"}],
                "country": [{"value":
                             "United Arab Emirates"}]}],
            "weather": [{"maxtempC": "24", "mintempC": "14",
                         "hourly": [{"chanceofrain": "0"},
                                    {"chanceofrain": "10"}]}],
        }
        with mock.patch.dict(os.environ,
                             {"JARVIS_SEARCH": "on"}), \
                mock.patch("core.weather._fetch_json",
                           side_effect=[OSError("timed out"),
                                        wttr]) as fetch_mock:
            result, detail = weather.get_weather_detailed(
                "Dubai")
        self.assertEqual(result["source"], "wttr.in")
        self.assertEqual(result["city"], "Dubai")
        self.assertEqual(result["temperature_c"], 17.0)
        self.assertEqual(result["feels_like_c"], 15.0)
        self.assertEqual(result["condition"], "clear")
        self.assertEqual(result["high_c"], 24.0)
        self.assertEqual(result["low_c"], 14.0)
        self.assertEqual(result["rain_chance_percent"], 10.0)
        self.assertIn("Open-Meteo: OSError timed out", detail)
        urls = [call[0][0] for call in fetch_mock.call_args_list]
        self.assertIn("api.open-meteo.com", urls[0])
        self.assertIn("wttr.in/Dubai?format=j1", urls[1])

    def test_weather_both_sources_fail_detail(self):
        with mock.patch.dict(os.environ,
                             {"JARVIS_SEARCH": "on"}), \
                mock.patch("core.weather._fetch_json",
                           side_effect=OSError("no route")):
            result, detail = weather.get_weather_detailed(
                "Dubai")
        self.assertIsNone(result)
        self.assertIn("Open-Meteo: OSError no route", detail)
        self.assertIn("wttr.in: OSError no route", detail)
        # Diagnose: plain fail only, no raw error internals.
        from core import health
        with mock.patch.dict(os.environ,
                             {"JARVIS_SEARCH": "on"}):
            lines = health.diagnose()
        self.assertTrue(any("Weather:" in line
                            and "fail una" in line
                            for line in lines), lines)
        self.assertNotIn("no route", "\n".join(lines))

    def test_fact_recall_beats_date_intent(self):
        # Live bug: "mage gym time eka kawadda?" answered the
        # date. Fact recall must win for kawadda/kiyada/mokakda.
        memory.remember("gym time", "heta 6ta")
        for phrase in ("mage gym time eka kawadda?",
                       "mage gym time eka kiyada?",
                       "mage gym time mokakda?"):
            reply = handle(phrase)
            self.assertIn("heta 6ta", reply, phrase)
            self.assertNotIn("Ada Dubai wala", reply, phrase)
        # Plain date question still gets the date.
        self.assertIn("Ada Dubai wala", handle("ada kawadda"))

    def test_remember_tool_saves_fact(self):
        with self._run_api([
                self._tool_call(
                    "remember_fact",
                    {"key": "gym time", "value": "heta 6ta"}),
                {"role": "assistant",
                 "content": "Hari, mathaka thiyagaththa: heta 6ta."},
        ]):
            reply = handle(
                "Heta gym yanna thiyenne 6ta kiyala "
                "mathaka thiyaganna puluwanda?")
        self.assertIn("mathaka thiyagaththa", reply)
        self.assertEqual(memory.recall("gym time"), "heta 6ta")

    def test_proposal_tool_creates_pending_only(self):
        proposal_json = json.dumps({
            "title": "Photo tool eka",
            "explanation": "Photo hadanna puluwan.",
            "risks": "API one wenna puluwan.",
            "files": [{"path": "core/photo.py",
                       "content": "# Photo tool\n\n\n"
                                  "def make():\n"
                                  "    return None\n"}]})
        with self._run_api([
                self._tool_call(
                    "create_proposal",
                    {"feature": "photo hadana tool ekak"}),
                # Nested proposal-generation completion (no tools).
                {"role": "assistant", "content": proposal_json},
                {"role": "assistant",
                 "content": "Proposal #1 haduwa. Card eka balala "
                            "approve karanna."},
        ]):
            reply = handle("Mata photo hadana ekak thibunanam hodai")
        self.assertIn("Proposal #1", reply)
        pending = proposals.pending_proposals()
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["status"], "pending")
        # Generation call carried no tools; final call got the
        # pending-only tool result.
        self.assertNotIn("tools", self.payloads[1])
        tool_msgs = [m for m in self.payloads[2]["messages"]
                     if m.get("role") == "tool"]
        result = json.loads(tool_msgs[0]["content"])
        self.assertTrue(result["created"])
        self.assertFalse(result["applied"])
        self.assertEqual(result["status"], "pending")

    def test_no_dangerous_tools_exist(self):
        self.assertEqual(
            tools.TOOL_NAMES,
            ["search_internet", "tor_browse", "get_weather",
             "get_time",
             "remember_fact",
             "recall_facts", "add_reminder", "list_reminders",
             "create_proposal", "request_kali_tool",
             "get_kali_status", "create_document",
             "list_documents", "read_document",
             "append_document", "draft_action",
             "list_actions"])
        for name in ("publish_post", "send_message", "send_email",
                     "delete", "approve_proposal",
                     "approve_kali_job", "approve_action",
                     "delete_document", "run_shell"):
            result = json.loads(tools.execute_tool(name, {}))
            self.assertIn("not available", result["error"])
            # No internal tool names leak to the brain reply.
            self.assertNotIn("available_tools", result)
            for tool_name in tools.TOOL_NAMES:
                self.assertNotIn(tool_name, result["error"])

    def test_tool_loop_max_three_rounds(self):
        calls = [self._tool_call("get_time", {},
                                 call_id="call_%d" % i)
                 for i in range(3)]
        with self._run_api(calls + [
                {"role": "assistant",
                 "content": "Dan welawa Dubai wala."}]):
            reply = handle("Mata wistharayak kiyanna puluwanda "
                           "ada dawas gana?")
        self.assertIn("Dubai", reply)
        # 3 tool rounds + 1 final no-tools completion.
        self.assertEqual(len(self.payloads), 4)
        self.assertNotIn("tools", self.payloads[3])

    def test_api_error_still_falls_back(self):
        with mock.patch(
                "core.models.api.urllib.request.urlopen",
                side_effect=urllib.error.URLError("down")):
            reply = handle("mata aluth idea ekak gana kiyanna")
        self.assertIn("API ekata sambandha wenna bari una", reply)
        self.assertIn("therenne na", reply)


class TestKaliAgentQueue(unittest.TestCase):
    """Kali jobs: approval gate + allowlist + outbound agent."""

    def setUp(self):
        data = memory._load()
        data["kali_jobs"] = []
        data["kali_agent"] = {}
        memory._save(data)

    def test_pending_job_never_polled_until_approved(self):
        job = kali.create_job("ping", "google.com")
        self.assertEqual(job["status"], "pending_approval")
        self.assertIsNone(kali.poll_job("test-kali"))
        reply = handle("kali job %d allow karanna" % job["id"])
        self.assertIn("approve kala", reply)
        claimed = kali.poll_job("test-kali")
        self.assertEqual(claimed["id"], job["id"])
        self.assertEqual(claimed["status"], "running")
        # Claimed once only: a second poll gets nothing.
        self.assertIsNone(kali.poll_job("test-kali"))
        done = kali.submit_result(job["id"], True, "64 bytes reply")
        self.assertEqual(done["status"], "done")
        self.assertIn("64 bytes", handle("kali jobs balanna"))

    def test_rejected_job_never_runs(self):
        job = kali.create_job("system_info", "")
        self.assertIn("reject kala",
                      handle("kali job %d epa" % job["id"]))
        self.assertIsNone(kali.poll_job("test-kali"))

    def test_allowlist_refuses_shell_exploit_and_public_nmap(self):
        for tool, target in (
                ("shell", "id"), ("hydra", "192.168.1.1"),
                ("nmap_scan", "8.8.8.8"),
                ("nmap_scan", "192.168.0.0/16"),
                ("ping", "google.com; rm -rf /"),
                ("ping", "$(reboot)"),
                ("whois", "not a domain")):
            with self.assertRaises(kali.KaliError, msg=(tool, target)):
                kali.create_job(tool, target)
        self.assertEqual(kali.all_jobs(), [])
        job = kali.create_job("nmap_scan", "192.168.1.0/24")
        self.assertEqual(job["target"], "192.168.1.0/24")

    def test_brain_tool_creates_pending_only(self):
        result = json.loads(tools.execute_tool(
            "request_kali_tool",
            {"tool": "ping", "target": "google.com"}))
        self.assertTrue(result["created"])
        self.assertEqual(result["status"], "pending_approval")
        self.assertFalse(result["ran"])
        refused = json.loads(tools.execute_tool(
            "request_kali_tool",
            {"tool": "nmap_scan", "target": "8.8.8.8"}))
        self.assertFalse(refused["created"])

    def test_agent_status_online_after_poll(self):
        self.assertFalse(kali.agent_status()["online"])
        self.assertIn("connect wela na", handle("kali jobs balanna"))
        kali.poll_job("lanka-kali")
        self.assertTrue(kali.agent_status()["online"])
        self.assertIn("online", handle("kali jobs balanna"))

    def test_agent_script_validates_and_runs_safely(self):
        import kali_agent
        self.assertIn("Hostname:", kali_agent.execute("system_info", ""))
        for tool, target in (("shell", "id"),
                             ("nmap_scan", "8.8.8.8"),
                             ("ping", "a.com && reboot")):
            with self.assertRaises(kali_agent.AgentError):
                kali_agent.execute(tool, target)
        # Ping goes through an argument list, never a shell.
        fake = mock.Mock(stdout="ping output", returncode=0)
        with mock.patch.object(kali_agent.shutil, "which",
                               return_value="/bin/ping"), \
                mock.patch.object(kali_agent.subprocess, "run",
                                  return_value=fake) as run:
            out = kali_agent.execute("ping", "google.com")
        self.assertEqual(out, "ping output")
        argv, kwargs = run.call_args
        self.assertEqual(argv[0],
                         ["/bin/ping", "-c", "4", "-W", "2",
                          "google.com"])
        self.assertFalse(kwargs["shell"])

    def test_server_endpoints_and_agent_token_cannot_approve(self):
        import server as server_module
        os.environ["JARVIS_TOKEN"] = "main-token"
        os.environ["JARVIS_KALI_TOKEN"] = "kali-token"
        httpd = server_module.make_server("127.0.0.1", 0)
        port = httpd.server_address[1]
        thread = threading.Thread(target=httpd.serve_forever,
                                  daemon=True)
        thread.start()

        def post(path, payload, token):
            request = urllib.request.Request(
                "http://127.0.0.1:%d%s" % (port, path),
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json",
                         "Authorization": "Bearer " + token})
            try:
                with urllib.request.urlopen(request,
                                            timeout=5) as resp:
                    return resp.status, json.loads(
                        resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                return exc.code, json.loads(exc.read().decode("utf-8"))

        try:
            job = kali.create_job("ping", "google.com")
            # Agent token polls (gets nothing: not approved yet)...
            status, data = post("/api/kali/agent/poll",
                                {"agent": "test"}, "kali-token")
            self.assertEqual((status, data["job"]), (200, None))
            # ...but can NEVER approve its own job.
            status, _ = post(
                "/api/kali/jobs/%d/approve" % job["id"], {},
                "kali-token")
            self.assertEqual(status, 401)
            self.assertEqual(kali.get_job(job["id"])["status"],
                             "pending_approval")
            # Main token approves; agent then claims + reports.
            status, _ = post(
                "/api/kali/jobs/%d/approve" % job["id"], {},
                "main-token")
            self.assertEqual(status, 200)
            status, data = post("/api/kali/agent/poll",
                                {"agent": "test"}, "kali-token")
            self.assertEqual(data["job"]["id"], job["id"])
            status, data = post(
                "/api/kali/agent/result",
                {"job_id": job["id"], "ok": True,
                 "output": "reply ok"}, "kali-token")
            self.assertEqual(data["job"]["status"], "done")
        finally:
            httpd.shutdown()
            os.environ.pop("JARVIS_TOKEN", None)
            os.environ.pop("JARVIS_KALI_TOKEN", None)


class TestStage2Documents(unittest.TestCase):
    """Documents: brain creates, chat lists/reads, token download."""

    def setUp(self):
        data = memory._load()
        data["documents"] = []
        memory._save(data)

    def test_brain_tool_creates_document(self):
        result = json.loads(tools.execute_tool(
            "create_document",
            {"title": "Gym plan",
             "content": "Monday: chest\nTuesday: legs"}))
        self.assertTrue(result["created"])
        doc = documents.get_document(result["document_id"])
        self.assertEqual(doc["title"], "Gym plan")
        self.assertIn("Tuesday: legs", doc["content"])
        listed = json.loads(tools.execute_tool("list_documents", {}))
        self.assertEqual(listed["count"], 1)
        read = json.loads(tools.execute_tool(
            "read_document", {"document_id": doc["id"]}))
        self.assertIn("Monday: chest",
                      read["document"]["content"])
        appended = json.loads(tools.execute_tool(
            "append_document",
            {"document_id": doc["id"], "text": "Wednesday: rest"}))
        self.assertTrue(appended["appended"])
        self.assertIn("Wednesday: rest",
                      documents.get_document(doc["id"])["content"])

    def test_chat_commands_exact_phrases(self):
        doc = documents.create_document("Shopping list", "Rice\nEggs")
        reply = handle("documents balanna")
        self.assertIn("Shopping list", reply)
        self.assertIn("#%d" % doc["id"], reply)
        reply = handle("document %d balanna" % doc["id"])
        self.assertIn("Rice", reply)
        self.assertIn("Download", reply)
        self.assertIn("document ekak na",
                      handle("document 999 balanna"))

    def test_caps_and_plain_text(self):
        with self.assertRaises(documents.DocumentError):
            documents.create_document("", "content")
        with self.assertRaises(documents.DocumentError):
            documents.create_document("Title", "  ")
        doc = documents.create_document(
            "T" * 500, "a\x00b" + "x" * 30000)
        self.assertLessEqual(len(doc["title"]),
                             documents.MAX_TITLE_LEN)
        self.assertLessEqual(len(doc["content"]),
                             documents.MAX_CONTENT_LEN)
        self.assertNotIn("\x00", doc["content"])
        with self.assertRaises(documents.DocumentError):
            documents.append_document(doc["id"], "more text")
        self.assertEqual(documents.filename(doc, "md").rsplit(".", 1)[1],
                         "md")
        self.assertNotIn("/", documents.filename(
            {"id": 1, "title": "../../etc/passwd"}, "txt"))

    def test_download_endpoint_requires_token(self):
        import server as server_module
        doc = documents.create_document("Letter", "Ayubowan Dulanjan")
        os.environ["JARVIS_TOKEN"] = "main-token"
        httpd = server_module.make_server("127.0.0.1", 0)
        thread = threading.Thread(target=httpd.serve_forever,
                                  daemon=True)
        thread.start()
        base = "http://127.0.0.1:%d" % httpd.server_address[1]

        def call(path, token=None):
            req = urllib.request.Request(base + path)
            if token:
                req.add_header("Authorization", "Bearer " + token)
            try:
                with urllib.request.urlopen(req, timeout=5) as resp:
                    return resp.status, json.loads(
                        resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                return exc.code, json.loads(
                    exc.read().decode("utf-8"))

        try:
            status, _ = call("/api/documents/%d" % doc["id"])
            self.assertEqual(status, 401)
            status, _ = call("/api/documents")
            self.assertEqual(status, 401)
            status, data = call("/api/documents/%d" % doc["id"],
                                token="main-token")
            self.assertEqual(status, 200)
            self.assertEqual(data["document"]["content"],
                             "Ayubowan Dulanjan")
            self.assertTrue(
                data["document"]["filename_txt"].endswith(".txt"))
            self.assertTrue(
                data["document"]["filename_md"].endswith(".md"))
            status, data = call("/api/documents", token="main-token")
            self.assertEqual(data["documents"][0]["title"], "Letter")
            self.assertNotIn("content", data["documents"][0])
            status, _ = call("/api/documents/999", token="main-token")
            self.assertEqual(status, 404)
        finally:
            httpd.shutdown()
            os.environ.pop("JARVIS_TOKEN", None)


class TestStage3Actions(unittest.TestCase):
    """Stage 3: draft -> Dulanjan approves -> copy-ready only.

    JARVIS has no Facebook/email credentials, so approval must
    NEVER publish/send or claim it did.
    """

    def setUp(self):
        data = memory._load()
        data["actions"] = []
        memory._save(data)

    def test_brain_tool_drafts_pending_only(self):
        result = json.loads(tools.execute_tool(
            "draft_action",
            {"kind": "facebook_post", "title": "Mythical Heart post",
             "content": "Hitha touch karana wadanak...",
             "target": "Mythical Heart"}))
        self.assertTrue(result["created"])
        self.assertEqual(result["status"], "pending_approval")
        self.assertFalse(result["published"])
        self.assertFalse(result["sent"])
        self.assertIn("mukuth publish/send kale na",
                      result["summary"])
        action = actions.get_action(result["action_id"])
        self.assertEqual(action["status"], "pending_approval")
        listed = json.loads(tools.execute_tool("list_actions", {}))
        self.assertEqual(listed["count"], 1)
        self.assertFalse(listed["actions"][0]["published"])
        # Bad kind refused, nothing stored.
        bad = json.loads(tools.execute_tool(
            "draft_action",
            {"kind": "tweet", "title": "x", "content": "y",
             "target": ""}))
        self.assertFalse(bad["created"])
        self.assertEqual(len(actions.all_actions()), 1)

    def test_approve_is_copy_ready_never_published(self):
        action = actions.create_action(
            "email", "Job application", "Ayubowan, mama Dulanjan.",
            "hr@example.com")
        reply = handle("action %d allow karanna" % action["id"])
        stored = actions.get_action(action["id"])
        self.assertEqual(stored["status"], "approved_ready")
        # Honest: explicitly NOT published/sent, copy guidance.
        self.assertIn("publish/send kale na", reply)
        self.assertIn("copy/download", reply)
        self.assertIn("Rocky", reply)
        self.assertIn("Ayubowan, mama Dulanjan.", reply)
        self.assertNotIn("publish kala ✅", reply)
        self.assertNotIn("send kala ✅", reply)
        # Copy text carries subject/target for email.
        copy = actions.copy_text(stored)
        self.assertIn("Subject: Job application", copy)
        self.assertIn("To: hr@example.com", copy)
        # Re-approve stays ready, still not published.
        again = handle("action %d allow karanna." % action["id"])
        self.assertIn("danatamath approve karala ready", again)
        self.assertIn("publish/send kale na", again)
        # List/read exact phrases.
        self.assertIn("approved_ready", handle("actions balanna"))
        self.assertIn("publish/send kale na",
                      handle("action %d balanna" % action["id"]))

    def test_reject_and_unknown(self):
        action = actions.create_action(
            "message", "Sahodarayata", "Kohomada?", "brother")
        reply = handle("action %d epa" % action["id"])
        self.assertIn("reject kala", reply)
        self.assertIn("Mukuth publish/send une na", reply)
        self.assertEqual(actions.get_action(action["id"])["status"],
                         "rejected")
        # Rejected cannot be approved afterwards.
        reply = handle("action %d allow karanna" % action["id"])
        self.assertIn("danatamath rejected", reply)
        self.assertIn("action ekak na",
                      handle("action 999 allow karanna"))
        data = memory._load()
        data["actions"] = []
        memory._save(data)
        self.assertIn("Thama actions na", handle("actions balanna"))
        # Caps / empty content.
        with self.assertRaises(actions.ActionError):
            actions.create_action("message", "T", "  ")
        big = actions.create_action(
            "message", "T" * 500, "x" * 30000)
        self.assertLessEqual(len(big["title"]),
                             actions.MAX_TITLE_LEN)
        self.assertLessEqual(len(big["content"]),
                             actions.MAX_CONTENT_LEN)
        self.assertNotIn("/", actions.filename(
            {"id": 1, "title": "../../etc/passwd"}))

    def test_action_endpoints_require_token_and_never_publish(self):
        import server as server_module
        action = actions.create_action(
            "facebook_post", "DHK post", "Design tip ekak.",
            "DHK Graphic")
        os.environ["JARVIS_TOKEN"] = "main-token"
        httpd = server_module.make_server("127.0.0.1", 0)
        thread = threading.Thread(target=httpd.serve_forever,
                                  daemon=True)
        thread.start()
        base = "http://127.0.0.1:%d" % httpd.server_address[1]

        def call(path, token=None, method="GET"):
            req = urllib.request.Request(base + path, method=method)
            if token:
                req.add_header("Authorization", "Bearer " + token)
            try:
                with urllib.request.urlopen(req, timeout=5) as resp:
                    return resp.status, json.loads(
                        resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                return exc.code, json.loads(
                    exc.read().decode("utf-8"))

        try:
            status, _ = call("/api/actions")
            self.assertEqual(status, 401)
            status, _ = call("/api/actions/%d/approve" % action["id"],
                             method="POST")
            self.assertEqual(status, 401)
            self.assertEqual(
                actions.get_action(action["id"])["status"],
                "pending_approval")
            status, data = call("/api/actions", token="main-token")
            self.assertEqual(status, 200)
            self.assertEqual(data["actions"][0]["status"],
                             "pending_approval")
            self.assertFalse(data["actions"][0]["published"])
            self.assertIn("Design tip", data["actions"][0]["copy_text"])
            status, data = call(
                "/api/actions/%d/approve" % action["id"],
                token="main-token", method="POST")
            self.assertEqual(status, 200)
            self.assertEqual(data["action"]["status"],
                             "approved_ready")
            self.assertFalse(data["action"]["published"])
            self.assertFalse(data["action"]["sent"])
            self.assertIn("publish/send kale na", data["reply"])
            self.assertTrue(
                data["action"]["filename_txt"].endswith(".txt"))
        finally:
            httpd.shutdown()
            os.environ.pop("JARVIS_TOKEN", None)


class TestVersionAndUpdateTime(unittest.TestCase):
    """IMG_2278: brain invented v1.0; update-time got clock."""

    def test_exact_version_phrase(self):
        reply = handle("Oyage version eka mokakda?")
        self.assertIn("JARVIS v" + version.VERSION, reply)
        self.assertEqual(version.VERSION, "2.3")
        self.assertNotIn("v1.0", reply)
        self.assertIn("Stage 3", reply)
        self.assertIn(version.UPDATED, reply)
        self.assertIn("v2.3", handle("version"))
        self.assertIn("v2.3", handle("what is your version?"))

    def test_exact_update_time_phrase_not_clock(self):
        reply = handle("Aluth update eka una welawa kiyada?")
        self.assertIn(version.UPDATED, reply)
        self.assertIn("v2.3", reply)
        self.assertNotIn("Dan welawa Dubai wala", reply)
        # Clock still works for the real time question.
        self.assertIn("Dan welawa", handle("welawa kiyada"))

    def test_update_reply_uses_latest_activity(self):
        data = memory._load()
        data["proposals"] = [{"id": 7, "title": "Wifi",
                              "status": "applied",
                              "created": "2026-12-26T21:40:00+04:00",
                              "decided": "2026-12-26T21:45:00+04:00"}]
        data["actions"] = [{"id": 3, "kind": "facebook_post",
                            "title": "Post", "content": "x",
                            "target": "Mythical Heart",
                            "status": "pending_approval",
                            "created": "2026-12-26T22:36:00+04:00",
                            "decided": ""}]
        data["history"] = [{"user": "kohomada",
                            "jarvis": "hodai",
                            "at": "2026-12-26T22:40:00+04:00"}]
        memory._save(data)
        reply = handle("Aluth update eka una welawa kiyada?")
        self.assertIn("2026-12-26 22:40", reply)
        self.assertIn("anthima kathawa", reply)
        self.assertNotIn("Dan welawa Dubai wala", reply)

    def test_updated_stamp_current_release(self):
        self.assertEqual(version.UPDATED,
                         "2027-01-02 06:05 Asia/Dubai")
        self.assertIn("06:05", handle(
            "Aluth update eka una welawa kiyada?"))

    def test_name_defaults_to_dulanjan(self):
        self.assertIn("Dulanjan", handle("mage nama mokakda"))
        self.assertIn("Dulanjan", handle("what is my name"))

    def test_status_mirrors_singlish(self):
        reply = handle("status")
        self.assertIn("wada karanawa", reply)
        self.assertNotIn("All commands are available", reply)
        self.assertIn("wada karanawa",
                      handle("status eka kohomada"))
        self.assertIn("commands", handle("what is your status"))

    def test_system_prompt_never_invent_version(self):
        prompt = language.system_prompt(language.SINGLISH)
        self.assertIn("VERSION RULE", prompt)
        self.assertIn("JARVIS v2.3", prompt)
        self.assertIn("NEVER invent a different version", prompt)


class TestWhatsAppWebhook(unittest.TestCase):
    """WhatsApp Cloud API door (2026-12-27): Dulanjan talks to
    JARVIS from WhatsApp. Meta cannot send JARVIS_TOKEN, so trust
    is the X-Hub-Signature-256 HMAC + Dulanjan-only allowlist.
    All values below are fake; no network is touched."""

    _ENV = {
        "JARVIS_WHATSAPP_VERIFY_TOKEN": "fake-verify-token",
        "JARVIS_WHATSAPP_APP_SECRET": "fake-app-secret",
        "JARVIS_WHATSAPP_ACCESS_TOKEN": "fake-access-token",
        "JARVIS_WHATSAPP_PHONE_NUMBER_ID": "1234567890",
        "JARVIS_WHATSAPP_ALLOWLIST": "+971 50 000 0001",
    }
    _DULANJAN = "971500000001"   # fake number, allowlisted above
    _STRANGER = "947700000002"   # fake number, not allowlisted

    def setUp(self):
        self._saved = {key: os.environ.get(key) for key in self._ENV}
        os.environ.update(self._ENV)
        os.environ.pop("JARVIS_WHATSAPP_GRAPH_VERSION", None)
        whatsapp._seen_ids.clear()
        self.addCleanup(self._restore)

    def _restore(self):
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        whatsapp._seen_ids.clear()

    def _payload(self, text="welawa kiyada", sender=None,
                 message_id="wamid.1", msg_type="text"):
        message = {"from": sender or self._DULANJAN,
                   "id": message_id, "type": msg_type}
        if msg_type == "text":
            message["text"] = {"body": text}
        return {"object": "whatsapp_business_account", "entry": [{
            "id": "0", "changes": [{"field": "messages", "value": {
                "messaging_product": "whatsapp",
                "metadata": {"phone_number_id": "1234567890"},
                "messages": [message]}}]}]}

    def _sign(self, raw, secret="fake-app-secret"):
        digest = hmac.new(secret.encode("utf-8"), raw,
                          hashlib.sha256).hexdigest()
        return "sha256=" + digest

    def test_verify_handshake(self):
        status, body = whatsapp.verify_webhook({
            "hub.mode": "subscribe",
            "hub.verify_token": "fake-verify-token",
            "hub.challenge": "123456789"})
        self.assertEqual((status, body), (200, "123456789"))
        for params in (
                {"hub.mode": "subscribe",
                 "hub.verify_token": "wrong",
                 "hub.challenge": "123456789"},
                {"hub.mode": "unsubscribe",
                 "hub.verify_token": "fake-verify-token",
                 "hub.challenge": "123456789"},
                {}):
            status, body = whatsapp.verify_webhook(params)
            self.assertEqual(status, 403)
            self.assertNotIn("123456789", body)

    def test_verify_not_configured_fails_closed(self):
        os.environ.pop("JARVIS_WHATSAPP_VERIFY_TOKEN")
        status, _ = whatsapp.verify_webhook({
            "hub.mode": "subscribe",
            "hub.verify_token": "fake-verify-token",
            "hub.challenge": "123456789"})
        self.assertEqual(status, 503)

    def test_signature_check(self):
        raw = b'{"entry": []}'
        self.assertTrue(
            whatsapp.valid_signature(raw, self._sign(raw)))
        self.assertFalse(whatsapp.valid_signature(
            raw, self._sign(raw, secret="wrong-secret")))
        self.assertFalse(whatsapp.valid_signature(
            b'{"entry": [1]}', self._sign(raw)))
        for header in ("", None, "sha1=abc", "sha256=xyz",
                       "sha256=" + "0" * 64):
            self.assertFalse(
                whatsapp.valid_signature(raw, header), header)

    def test_signature_no_secret_fails_closed(self):
        raw = b'{"entry": []}'
        header = self._sign(raw)
        os.environ.pop("JARVIS_WHATSAPP_APP_SECRET")
        self.assertFalse(whatsapp.valid_signature(raw, header))

    def test_allowlist_normalizes_and_fails_closed(self):
        self.assertTrue(whatsapp.is_allowed(self._DULANJAN))
        self.assertTrue(whatsapp.is_allowed("+971500000001"))
        self.assertTrue(whatsapp.is_allowed("00971500000001"))
        self.assertFalse(whatsapp.is_allowed(self._STRANGER))
        self.assertFalse(whatsapp.is_allowed(""))
        os.environ["JARVIS_WHATSAPP_ALLOWLIST"] = ""
        self.assertFalse(whatsapp.is_allowed(self._DULANJAN))
        os.environ["JARVIS_WHATSAPP_ALLOWLIST"] = \
            "947700000002, 971500000001"
        self.assertTrue(whatsapp.is_allowed(self._STRANGER))
        self.assertTrue(whatsapp.is_allowed(self._DULANJAN))

    def test_parse_messages_ignores_statuses_and_junk(self):
        payload = self._payload()
        value = payload["entry"][0]["changes"][0]["value"]
        value["statuses"] = [{"id": "wamid.0", "status": "read",
                              "recipient_id": self._DULANJAN}]
        messages = whatsapp.parse_messages(payload)
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0]["text"], "welawa kiyada")
        self.assertEqual(messages[0]["from"], self._DULANJAN)
        for junk in (None, [], {}, {"entry": "x"},
                     {"entry": [{"changes": [{"value": {
                         "statuses": [{"status": "sent"}]}}]}]}):
            self.assertEqual(whatsapp.parse_messages(junk), [])

    def test_process_allowed_message_replies(self):
        sent = []
        summary = whatsapp.process_payload(
            self._payload(),
            responder=lambda text: "Dan welawa Dubai wala 3:30 AM.",
            sender=lambda to, body: sent.append((to, body)))
        self.assertEqual(summary["replied"], 1)
        self.assertEqual(sent, [(self._DULANJAN,
                                 "Dan welawa Dubai wala 3:30 AM.")])

    def test_process_stranger_gets_silence(self):
        calls = []
        summary = whatsapp.process_payload(
            self._payload(sender=self._STRANGER),
            responder=lambda text: calls.append(text) or "reply",
            sender=lambda to, body: calls.append((to, body)))
        self.assertEqual(summary["ignored"], 1)
        self.assertEqual(summary["replied"], 0)
        self.assertEqual(calls, [])

    def test_process_duplicate_retry_not_answered_twice(self):
        sent = []
        for _ in range(2):
            summary = whatsapp.process_payload(
                self._payload(message_id="wamid.retry"),
                responder=lambda text: "reply",
                sender=lambda to, body: sent.append(body))
        self.assertEqual(summary["duplicates"], 1)
        self.assertEqual(len(sent), 1)

    def test_process_non_text_honest_reply(self):
        sent = []
        summary = whatsapp.process_payload(
            self._payload(msg_type="image"),
            responder=lambda text: "should not be called",
            sender=lambda to, body: sent.append(body))
        self.assertEqual(summary["replied"], 1)
        self.assertIn("photo/voice balanna ba", sent[0])

    def test_process_send_failure_counted_not_raised(self):
        def broken(to, body):
            raise whatsapp.WhatsAppSendError("status 401")
        summary = whatsapp.process_payload(
            self._payload(), responder=lambda text: "reply",
            sender=broken)
        self.assertEqual(summary["failed"], 1)
        self.assertEqual(summary["replied"], 0)

    def test_send_text_graph_payload(self):
        captured = {}

        class FakeResponse:
            def read(self):
                return b'{"messages": [{"id": "wamid.out"}]}'

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        def fake_urlopen(request, timeout=None):
            captured["url"] = request.full_url
            captured["headers"] = dict(request.header_items())
            captured["body"] = json.loads(
                request.data.decode("utf-8"))
            captured["timeout"] = timeout
            return FakeResponse()

        with mock.patch.object(whatsapp.urllib.request, "urlopen",
                               fake_urlopen):
            sent = whatsapp.send_text("+971 50 000 0001", "Ayubowan")
        self.assertEqual(sent, 1)
        self.assertEqual(
            captured["url"],
            "https://graph.facebook.com/v23.0/1234567890/messages")
        self.assertEqual(captured["headers"]["Authorization"],
                         "Bearer fake-access-token")
        self.assertEqual(captured["body"]["messaging_product"],
                         "whatsapp")
        self.assertEqual(captured["body"]["to"], self._DULANJAN)
        self.assertEqual(captured["body"]["type"], "text")
        self.assertEqual(captured["body"]["text"]["body"], "Ayubowan")

    def test_send_text_chunks_long_reply(self):
        bodies = []

        class FakeResponse:
            def read(self):
                return b"{}"

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        def fake_urlopen(request, timeout=None):
            bodies.append(json.loads(
                request.data.decode("utf-8"))["text"]["body"])
            return FakeResponse()

        with mock.patch.object(whatsapp.urllib.request, "urlopen",
                               fake_urlopen):
            sent = whatsapp.send_text(self._DULANJAN, "a " * 3000)
        self.assertEqual(sent, 2)
        self.assertTrue(all(len(body) <= 4000 for body in bodies))

    def test_send_text_not_configured_names_var_no_secret(self):
        os.environ.pop("JARVIS_WHATSAPP_ACCESS_TOKEN")
        with self.assertRaises(
                whatsapp.WhatsAppNotConfigured) as ctx:
            whatsapp.send_text(self._DULANJAN, "hi")
        self.assertIn("JARVIS_WHATSAPP_ACCESS_TOKEN", str(ctx.exception))
        self.assertNotIn("fake-access-token", str(ctx.exception))

    def test_send_text_http_error_status_only_no_secret(self):
        error = urllib.error.HTTPError(
            "https://graph.facebook.com", 401, "unauthorized",
            hdrs=None, fp=None)
        with mock.patch.object(whatsapp.urllib.request, "urlopen",
                               side_effect=error):
            with self.assertRaises(
                    whatsapp.WhatsAppSendError) as ctx:
                whatsapp.send_text(self._DULANJAN, "hi")
        self.assertIn("401", str(ctx.exception))
        self.assertNotIn("fake-access-token", str(ctx.exception))

    def test_status_never_shows_secrets_or_numbers(self):
        line = whatsapp.status()
        self.assertIn("connect wela", line)
        self.assertIn("allowlist numbers: 1", line)
        for secret in ("fake-verify-token", "fake-app-secret",
                       "fake-access-token", "1234567890",
                       self._DULANJAN):
            self.assertNotIn(secret, line)
        os.environ.pop("JARVIS_WHATSAPP_APP_SECRET")
        self.assertIn("thama connect karala na", whatsapp.status())
        self.assertIn("app secret", whatsapp.status())


class TestWhatsAppServerEndpoint(unittest.TestCase):
    """The /webhook/whatsapp door on the real HTTP server:
    signature trust instead of JARVIS_TOKEN, fast 200 ack,
    reply sent only to Dulanjan's allowlisted number."""

    @classmethod
    def setUpClass(cls):
        import server as server_module
        cls.module = server_module
        cls._saved = {}
        env = dict(TestWhatsAppWebhook._ENV)
        # JARVIS_TOKEN set on purpose: the webhook must work
        # without it (Meta cannot send it), signature only.
        env["JARVIS_TOKEN"] = "test-token-123"
        for key, value in env.items():
            cls._saved[key] = os.environ.get(key)
            os.environ[key] = value
        cls.httpd = server_module.make_server("127.0.0.1", 0)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(
            target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        for key, value in cls._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def setUp(self):
        whatsapp._seen_ids.clear()
        self.addCleanup(whatsapp._seen_ids.clear)

    def _get(self, path):
        try:
            with urllib.request.urlopen(
                    "http://127.0.0.1:%d%s" % (self.port, path),
                    timeout=5) as response:
                return response.status, response.read().decode()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode()

    def _post(self, payload, sign=True, secret="fake-app-secret"):
        raw = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if sign:
            digest = hmac.new(secret.encode("utf-8"), raw,
                              hashlib.sha256).hexdigest()
            headers["X-Hub-Signature-256"] = "sha256=" + digest
        request = urllib.request.Request(
            "http://127.0.0.1:%d/webhook/whatsapp" % self.port,
            data=raw, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=5) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode())

    def _payload(self, sender, message_id):
        return TestWhatsAppWebhook()._payload(
            sender=sender, message_id=message_id)

    def test_get_verify_challenge(self):
        status, body = self._get(
            "/webhook/whatsapp?hub.mode=subscribe"
            "&hub.verify_token=fake-verify-token"
            "&hub.challenge=987654321")
        self.assertEqual((status, body), (200, "987654321"))
        status, body = self._get(
            "/webhook/whatsapp?hub.mode=subscribe"
            "&hub.verify_token=wrong&hub.challenge=987654321")
        self.assertEqual(status, 403)
        self.assertNotIn("987654321", body)

    def test_post_bad_signature_refused_no_reply(self):
        with mock.patch.object(whatsapp, "send_text") as send:
            status, _ = self._post(
                self._payload(TestWhatsAppWebhook._DULANJAN,
                              "wamid.bad"),
                secret="wrong-secret")
            status2, _ = self._post(
                self._payload(TestWhatsAppWebhook._DULANJAN,
                              "wamid.unsigned"),
                sign=False)
        self.assertEqual(status, 403)
        self.assertEqual(status2, 403)
        send.assert_not_called()

    def test_post_no_app_secret_refused(self):
        saved = os.environ.pop("JARVIS_WHATSAPP_APP_SECRET")
        try:
            with mock.patch.object(whatsapp, "send_text") as send:
                status, _ = self._post(
                    self._payload(TestWhatsAppWebhook._DULANJAN,
                                  "wamid.nosecret"))
        finally:
            os.environ["JARVIS_WHATSAPP_APP_SECRET"] = saved
        self.assertEqual(status, 503)
        send.assert_not_called()

    def test_post_allowed_message_acks_and_replies(self):
        with mock.patch.object(whatsapp, "send_text") as send:
            status, data = self._post(
                self._payload(TestWhatsAppWebhook._DULANJAN,
                              "wamid.ok"))
            self.assertEqual(status, 200)
            self.assertEqual(data["status"], "ok")
            deadline = time.time() + 5
            while not send.called and time.time() < deadline:
                time.sleep(0.05)
        send.assert_called_once()
        to, reply = send.call_args[0]
        self.assertEqual(to, TestWhatsAppWebhook._DULANJAN)
        self.assertIn("Dan welawa Dubai wala", reply)

    def test_post_stranger_acks_but_no_reply(self):
        with mock.patch.object(whatsapp, "send_text") as send:
            status, _ = self._post(
                self._payload(TestWhatsAppWebhook._STRANGER,
                              "wamid.stranger"))
            self.assertEqual(status, 200)
            time.sleep(0.5)  # give the worker thread its chance
        send.assert_not_called()


class TestTorBrowser(unittest.TestCase):
    """Tor door (2027-01-02): read-only, .onion + clearnet."""

    def test_validate_url(self):
        self.assertEqual(tor_browser.validate_url("example.com"),
                         "https://example.com/")
        onion = "a" * 56 + ".onion"
        self.assertIn(onion, tor_browser.validate_url(onion))
        for bad in ("http://127.0.0.1/admin", "http://10.0.0.1/",
                    "http://localhost:8765/", "ftp://example.com/",
                    "https://user:pass@example.com/",
                    "not a url", ""):
            with self.assertRaises(tor_browser.TorError):
                tor_browser.validate_url(bad)

    def test_extract_text_drops_scripts(self):
        title, text = tor_browser.extract_text(
            "<title>Hi</title><script>evil()</script>"
            "<style>x{}</style><p>Hello <b>world</b></p>")
        self.assertEqual(title, "Hi")
        self.assertIn("Hello world", text)
        self.assertNotIn("evil", text)

    def test_extract_text_skips_navigation(self):
        title, text = tor_browser.extract_text(
            "<title>Sri Lanka</title>"
            "<nav>Main menu <img src='x.png'><br>Contents</nav>"
            "<div class='vector-language'>Suomi Francais</div>"
            "<p>Sri Lanka is an island country.</p>"
            "<footer>Copyright</footer>")
        self.assertIn("island country", text)
        self.assertNotIn("Main menu", text)
        self.assertNotIn("Suomi", text)
        self.assertNotIn("Copyright", text)

    def test_extract_text_wikipedia_structure(self):
        # Regression: "vector-" hint matched vector-body and
        # swallowed the article; void tags broke skip stack.
        title, text = tor_browser.extract_text(
            "<html class='vector-feature-language-in-header'>"
            "<title>Sri Lanka - Wikipedia</title>"
            "<div class='vector-header-container'>menu</div>"
            "<main class='mw-body'>"
            "<div id='bodyContent' class='vector-body'>"
            "<p>Sri Lanka is an island country.</p>"
            "</div></main><footer>footer</footer>")
        self.assertIn("island country", text)
        self.assertNotIn("menu", text)

    def test_parse_duckduckgo(self):
        page = ('<a class="result__a" href="//duckduckgo.com/l/'
                '?uddg=https%3A%2F%2Fexample.com%2F">Example</a>'
                '<a class="result__snippet">A site</a>')
        results = tor_browser.parse_duckduckgo(page)
        self.assertEqual(results[0]["link"], "https://example.com/")
        self.assertEqual(results[0]["snippet"], "A site")

    def test_tor_status_command_honest_when_off(self):
        with mock.patch.dict(os.environ, {"JARVIS_TOR": "off"}):
            self.assertIn("off", handle("tor status"))

    def test_tor_fetch_command_uses_tor(self):
        page = {"url": "https://example.com/", "title": "Example",
                "text": "Hello from Tor", "status": 200,
                "onion": False, "via": "tor"}
        with mock.patch.object(tor_browser, "fetch",
                               return_value=page) as fetch:
            reply = handle("tor: https://example.com")
        fetch.assert_called_once()
        self.assertIn("Hello from Tor", reply)
        self.assertIn("Tor", reply)

    def test_onion_link_always_goes_via_tor(self):
        onion = "https://" + "b" * 56 + ".onion/"
        page = {"url": onion, "title": "Onion", "text": "secret page",
                "status": 200, "onion": True, "via": "tor"}
        with mock.patch.object(tor_browser, "fetch",
                               return_value=page) as fetch:
            reply = handle("me link eka balanna " + onion)
        fetch.assert_called_once()
        self.assertIn("secret page", reply)

    def test_tor_search_command(self):
        results = [{"title": "Sri Lanka", "snippet": "Island",
                    "link": "https://example.com/lk"}]
        with mock.patch.object(tor_browser, "search",
                               return_value=results):
            reply = handle("tor search: Sri Lanka")
        self.assertIn("Sri Lanka", reply)
        self.assertIn("https://example.com/lk", reply)

    def test_tor_tool_refuses_private_and_never_falls_back(self):
        out = json.loads(tools.execute_tool(
            "tor_browse", {"url": "http://192.168.1.1/",
                           "query": ""}))
        self.assertFalse(out["found"])
        self.assertIn("tor_browse", tools.TOOL_NAMES)

    def test_parse_bing_decodes_redirect(self):
        page = ('<li class="b_algo"><h2><a href="https://www.'
                'bing.com/ck/a?!&amp;&amp;u=a1aHR0cHM6Ly9leGFtcGxl'
                'LmNvbS8&amp;ntb=1">Example</a></h2>'
                '<p>A site</p></li>')
        results = tor_browser.parse_bing(page)
        self.assertEqual(results[0]["link"], "https://example.com/")
        self.assertEqual(results[0]["title"], "Example")
        self.assertEqual(results[0]["snippet"], "A site")

    def test_tor_search_relevance_guard(self):
        self.assertTrue(tor_browser._is_relevant(
            "Sri Lanka", {"title": "Sri Lanka - Wikipedia",
                          "snippet": "island country",
                          "link": "https://en.wikipedia.org/"}))
        self.assertFalse(tor_browser._is_relevant(
            "Dubai weather", {"title": "Zhihu question",
                              "snippet": "unrelated",
                              "link": "https://www.zhihu.com/"}))

    def test_parse_wikipedia_opensearch(self):
        page = json.dumps(["Sri Lanka", ["Sri Lanka"],
                           ["Island country"],
                           ["https://en.wikipedia.org/wiki/Sri_Lanka"]])
        results = tor_browser.parse_wikipedia_opensearch(page)
        self.assertEqual(results[0]["title"], "Sri Lanka")
        self.assertIn("wikipedia.org", results[0]["link"])

    def test_tor_search_onion_relevance(self):
        self.assertTrue(tor_browser._is_relevant(
            "ethical hacking onion links",
            {"title": "Hacking forum", "snippet": "",
             "link": "http://abc.onion/"}))
        self.assertFalse(tor_browser._is_relevant(
            "Sri Lanka", {"title": "SRI International",
                          "snippet": "research",
                          "link": "https://www.sri.com/"}))

    def test_parse_ahmia_onion_results(self):
        page = ('<a href="http://juhanurmihxlp77nkq76byazcldy2'
                'hlmovfu2epvl5ankdibsot4csyd.onion/">Ahmia</a>'
                '<a href="/search/redirect?search_url=http%3A%2F'
                '%2Fexamplehackingforum1234567890abcdefghijklmnop'
                'qrstuvwxyz.onion%2F">Hacking Forum</a>')
        results = tor_browser.parse_ahmia(page)
        self.assertEqual(len(results), 1)
        self.assertIn(".onion", results[0]["link"])
        self.assertEqual(results[0]["title"], "Hacking Forum")

    def test_decode_chunked_gzip_order(self):
        # Live bug: example.com via Tor came back garbled
        # because gzip was undone before de-chunking.
        import gzip as gzip_module
        raw = gzip_module.compress(b"<title>Example</title>hi")
        chunked = (b"%x\r\n" % len(raw)) + raw + b"\r\n0\r\n\r\n"
        text = tor_browser._decode_body(
            {"content-encoding": "gzip",
             "transfer-encoding": "chunked",
             "content-type": "text/html; charset=utf-8"}, chunked)
        self.assertIn("Example", text)

    def test_docker_starts_tor_with_jarvis(self):
        root = Path(__file__).resolve().parent.parent
        dockerfile = (root / "Dockerfile").read_text()
        start = (root / "start.sh").read_text()
        self.assertIn("install -y --no-install-recommends tor",
                      dockerfile)
        self.assertIn("start.sh", dockerfile)
        self.assertIn("--SocksPort 127.0.0.1:9050", start)
        self.assertIn("--ClientOnly 1", start)


if __name__ == "__main__":
    unittest.main()
