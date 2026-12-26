"""API model adapter (optional, needs internet + your own key).

Works with any OpenAI-compatible chat API. The default is Groq's
free tier, so Dulanjan can give JARVIS a smart conversation brain
for $0 now and remove it later - his memory and conversation
history live in JARVIS's own permanent memory (core/memory.py),
never only inside the API, so removing the API loses nothing.

Setup, secrets ONLY in environment variables - never in code, never
in this repository, never in chat:
  set JARVIS_MODEL=api
  set JARVIS_API_KEY=<your key>   (cloud: set it in cloud settings)
  set JARVIS_API_BASE=https://api.groq.com/openai/v1   (optional)
  set JARVIS_API_MODEL=openai/gpt-oss-120b             (optional)

Note (checked 2026-12-26): Groq retired llama-3.3-70b-versatile
from its free tier on 2026-08-16; openai/gpt-oss-120b is a current
free chat model there (openai/gpt-oss-20b is the faster fallback).
Free limits change - check the provider console. If the key is
missing, the limit is hit, or the network fails, JARVIS says so in
the user's language and falls back to search / the rule brain.
The key is never printed or logged.

Privacy: when this brain is on, the user's question, a short
summary of saved facts/taught answers, and the recent conversation
history are sent to the API provider so it can answer with context.
Nothing is sent when JARVIS_MODEL is not api/deepseek.
"""

import json
import os
import re
import urllib.error
import urllib.request

from core import memory
from core.language import system_prompt
from core.models.base import ModelAdapter, unavailable

TIMEOUT_SECONDS = 20
HISTORY_TURNS = 20       # recent turns sent for context
_HISTORY_CHARS = 500     # per side, keeps free-tier token limits safe
_MAX_FACTS = 20
_MAX_LEARNED = 20


def _memory_context():
    """Short facts/taught-answers summary for the system prompt."""
    lines = []
    facts = memory.all_facts()
    for key in sorted(facts)[:_MAX_FACTS]:
        lines.append("- %s: %s" % (key, str(facts[key])[:200]))
    learned = memory.all_learned()[-_MAX_LEARNED:]
    for item in learned:
        lines.append("- Taught: %s = %s"
                     % (str(item.get("q", ""))[:200],
                        str(item.get("a", ""))[:200]))
    if not lines:
        return ""
    return ("\nWhat Dulanjan asked you to remember (use it, never "
            "invent more):\n" + "\n".join(lines))


def build_messages(text, lang):
    """System prompt + memory summary + recent history + question."""
    messages = [{"role": "system",
                 "content": system_prompt(lang) + _memory_context()}]
    for turn in memory.all_history(limit=HISTORY_TURNS):
        user = str(turn.get("user", ""))[:_HISTORY_CHARS].strip()
        reply = str(turn.get("jarvis", ""))[:_HISTORY_CHARS].strip()
        if user:
            messages.append({"role": "user", "content": user})
        if reply:
            messages.append({"role": "assistant", "content": reply})
    messages.append({"role": "user", "content": text})
    return messages


class ApiModel(ModelAdapter):
    name = "api"
    default_base = "https://api.groq.com/openai/v1"
    default_model = "openai/gpt-oss-120b"

    def _key(self):
        return os.environ.get("JARVIS_API_KEY", "").strip()

    def configured(self):
        """True when a key is set, so routing may use this brain."""
        return bool(self._key())

    def _base(self):
        base = (os.environ.get("JARVIS_API_BASE", "").strip()
                or self.default_base).rstrip("/")
        if base.endswith("/chat/completions"):
            base = base[:-len("/chat/completions")]
        return base

    def _model_name(self):
        return (os.environ.get("JARVIS_API_MODEL", "").strip()
                or self.default_model)

    def status(self):
        if not self._key():
            return ("not set up: JARVIS_API_KEY is empty "
                    "(offline brain used)")
        return ("ready (%s via %s, free API brain - questions + "
                "recent history go to the provider; memory/history "
                "stay in JARVIS)"
                % (self._model_name(), self._base()))

    def generate(self, text, lang):
        return self.generate_raw(build_messages(text, lang),
                                 max_tokens=800, lang=lang)

    def generate_raw(self, messages, max_tokens=800,
                     lang="singlish"):
        """One completion for caller-built messages (proposals).

        Same key/error handling as chat; raises ModelUnavailable
        with a message in the user's language on any failure.
        """
        key = self._key()
        if not key:
            unavailable(
                lang,
                "API key එකක් set කරලා නැහැ. ඒක code එකේ දාන්න "
                "එපා, environment variable එකක් විදිහට විතරක් "
                "දාන්න. එතකන් මම offline වැඩ කරනවා.",
                "API key ekak set karala na. Eka code eke danna epa, "
                "environment variable ekak widihata witharak danna. "
                "Ethakan mama offline wada karanawa.",
                "No API key is set. Set JARVIS_API_KEY as an "
                "environment variable only. Until then I work offline.",
            )
        payload = {
            "model": self._model_name(),
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": 0.7,
        }
        if self._model_name().startswith("openai/gpt-oss"):
            # Reasoning models: keep thinking short so replies are
            # fast and free-tier tokens are not burned on thinking.
            payload["reasoning_effort"] = "low"
        request = urllib.request.Request(
            self._base() + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + key},
        )
        try:
            with urllib.request.urlopen(
                    request, timeout=TIMEOUT_SECONDS) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                unavailable(
                    lang,
                    "Free API එකේ අද limit එක ඉවරයි වගේ. ටිකක් "
                    "ඉඳලා ආයෙත් try කරන්න; එතකන් මම offline "
                    "විදිහට උත්තර දෙන්නම්.",
                    "Free API eke ada limit eka iwarai wage. Tikak "
                    "indala ayeth try karanna; ethakan mama offline "
                    "widihata uththara dennam.",
                    "The free API limit looks used up for now. Try "
                    "again later; I'll answer offline meanwhile.",
                )
            if exc.code in (401, 403):
                unavailable(
                    lang,
                    "API key එක පිළිගත්තේ නැහැ. Render Environment "
                    "එකේ JARVIS_API_KEY එක හරිද බලන්න (key එක "
                    "chat එකට එවන්න එපා).",
                    "API key eka piligatthe na. Render Environment "
                    "eke JARVIS_API_KEY eka harida balanna (key eka "
                    "chat ekata ewanna epa).",
                    "The API key was rejected. Check JARVIS_API_KEY "
                    "in the Render Environment (never send the key "
                    "in chat).",
                )
            unavailable(
                lang,
                "API එකෙන් error එකක් ආවා. මම offline විදිහට "
                "උත්තර දෙන්නම්.",
                "API eken error ekak awa. Mama offline widihata "
                "uththara dennam.",
                "The API returned an error. I'll answer offline "
                "instead.",
            )
        except (urllib.error.URLError, ValueError, OSError):
            unavailable(
                lang,
                "API එකට සම්බන්ධ වෙන්න බැරි වුණා. Internet එක "
                "check කරන්න. මම offline විදිහට උත්තර දෙන්නම්.",
                "API ekata sambandha wenna bari una. Internet eka "
                "check karanna. Mama offline widihata uththara dennam.",
                "Could not reach the API. Check the internet; "
                "I'll answer offline instead.",
            )
        try:
            reply = data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError, AttributeError):
            reply = ""
        # Some reasoning models leak <think>...</think> into content.
        reply = re.sub(r"<think>.*?</think>", "", reply,
                       flags=re.DOTALL).strip()
        if not reply:
            unavailable(
                lang,
                "API එකෙන් ආපු උත්තරය කියවන්න බැරි වුණා.",
                "API eken apu uththaraya kiyawanna bari una.",
                "Could not read the API reply.",
            )
        return reply


class DeepSeekModel(ApiModel):
    name = "deepseek"
    default_base = "https://api.deepseek.com"
    default_model = "deepseek-chat"
