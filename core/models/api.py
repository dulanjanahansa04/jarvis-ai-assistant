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

Stage 1 tools (2026-12-26): chat requests carry the safe tool
definitions from core/tools.py (search, time, remember/recall,
reminders, create-proposal-pending-only) with tool_choice=auto.
The brain decides when to call one; results are fed back (max 3
tool rounds) and the brain writes the final reply in the user's
language. No tool can publish, send, delete or approve. Any API
or tool failure raises ModelUnavailable / returns an error result
so existing routing (search / teach fallback) still applies.
"""

import base64
import json
import os
import re
import urllib.error
import urllib.request

from core import memory, tools
from core.language import clean_reply, system_prompt
from core.models.base import ModelAdapter, ModelUnavailable, unavailable

TIMEOUT_SECONDS = 15
MAX_TOOL_ROUNDS = 3
# Trimmed 2026-12-26 (reply delay): 20 turns x 500 chars x2 sides
# was ~20k chars of context on every chat reply. 10 recent turns
# is plenty for continuity; older recall is answered locally
# from permanent history (commands._history_recall_reply).
HISTORY_TURNS = 10
_HISTORY_CHARS = 300
_MAX_FACTS = 10
_MAX_LEARNED = 10


def _memory_context(data=None):
    """Short facts/taught-answers summary for the system prompt."""
    lines = []
    data = data if data is not None else memory._load()
    facts = data.get("facts", {})
    for key in sorted(facts)[:_MAX_FACTS]:
        lines.append("- %s: %s" % (key, str(facts[key])[:120]))
    learned = data.get("learned", [])[-_MAX_LEARNED:]
    for item in learned:
        lines.append("- Taught: %s = %s"
                     % (str(item.get("q", ""))[:120],
                        str(item.get("a", ""))[:120]))
    if not lines:
        return ""
    return ("\nWhat Dulanjan asked you to remember (use it, never "
            "invent more):\n" + "\n".join(lines))


def build_messages(text, lang):
    """System prompt + memory summary + recent history + question."""
    data = memory._load()  # one load for facts+learned+history
    messages = [{"role": "system",
                 "content": system_prompt(lang) + _memory_context(data)}]
    for turn in data.get("history", [])[-HISTORY_TURNS:]:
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
        """Chat with Stage 1 tools: the brain may call a tool,
        get the real result back, then answer in `lang`.

        Brief replies, minimal thinking = fastest. Max 3 tool
        rounds; after that one final no-tools completion forces
        a text answer from the results already gathered. Any
        API failure raises ModelUnavailable so routing falls
        back to search / teach exactly as before.
        """
        messages = build_messages(text, lang)
        completed = []  # real side effects already done this turn
        for _round in range(MAX_TOOL_ROUNDS):
            try:
                message = self._completion(
                    messages, max_tokens=500, lang=lang,
                    reasoning="minimal", use_tools=True)
            except ModelUnavailable:
                # Caption bug: draft_action already created the
                # action, then the follow-up API call errored and
                # Dulanjan was told "API error / offline" while
                # the card sat there - a contradiction. What was
                # really done wins over the error note.
                if completed:
                    return "\n".join(completed)
                raise
            tool_calls = message.get("tool_calls") or []
            if not tool_calls:
                return self._final_or_completed(
                    message, lang, completed)
            # Keep the assistant tool-call message exactly as the
            # provider sent it (Gemini may attach extra fields
            # it expects back), then one tool result per call.
            messages.append(message)
            for call in tool_calls:
                function = call.get("function") or {}
                result = tools.execute_tool(
                    function.get("name", ""),
                    function.get("arguments", ""), lang)
                summary = self._completed_summary(result, lang)
                if summary:
                    completed.append(summary)
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.get("id", ""),
                    "name": function.get("name", ""),
                    "content": result,
                })
        try:
            message = self._completion(
                messages, max_tokens=500, lang=lang,
                reasoning="minimal", use_tools=False)
        except ModelUnavailable:
            if completed:
                return "\n".join(completed)
            raise
        return self._final_or_completed(message, lang, completed)

    @staticmethod
    def _completed_summary(result, lang):
        """User-facing summary if a tool really changed something."""
        try:
            data = json.loads(result)
        except (TypeError, ValueError):
            return ""
        if not isinstance(data, dict) or data.get("error"):
            return ""
        if data.get("summary") and (data.get("created")
                                    or data.get("appended")):
            return clean_reply(str(data["summary"]), lang)
        if data.get("created") and data.get("document_id"):
            return "Document #%d haduwa: %s. Download card eka " \
                   "chat ekata yatin thiyenawa." % (
                       data["document_id"], data.get("title", ""))
        if data.get("appended"):
            return "Document #%d ekata add kala." % data["document_id"]
        if data.get("remembered"):
            return "Hari, mathaka thiyagaththa: %s = %s." % (
                data.get("key", ""), data.get("value", ""))
        if data.get("reminder_added") or data.get("added_reminder"):
            return "Hari, reminder eka damma."
        return ""

    @classmethod
    def _final_or_completed(cls, message, lang, completed):
        try:
            reply = cls._content_or_unavailable(message, lang)
        except ModelUnavailable:
            if completed:
                return "\n".join(completed)
            raise
        # Brain claiming an API failure after a tool succeeded
        # is the same contradiction - trust the real result.
        if completed and re.search(
                r"API (eken|error)|offline widihata|bari una|"
                r"hadanna bari|create karanna bari", reply, re.I):
            return "\n".join(completed)
        return reply

    @staticmethod
    def _content_or_unavailable(message, lang, clean=True):
        reply = str(message.get("content") or "").strip()
        # Some reasoning models leak <think>...</think> into content.
        reply = re.sub(r"<think>.*?</think>", "", reply,
                       flags=re.DOTALL).strip()
        if clean:
            # No internal tool names / known misspellings reach
            # Dulanjan (proposal code via generate_raw is exempt).
            reply = clean_reply(reply, lang)
        if not reply:
            unavailable(
                lang,
                "API එකෙන් ආපු උත්තරය කියවන්න බැරි වුණා.",
                "API eken apu uththaraya kiyawanna bari una.",
                "Could not read the API reply.",
            )
        return reply

    def describe_image(self, data, mime, question=""):
        """Vision: describe an uploaded photo in Singlish.

        Same key/model/base as chat (live: Gemini flash-lite).
        The image travels as an image_url data URI, in memory
        only. No key -> _completion raises the honest
        ModelUnavailable message; never claim success.
        """
        ask = (question or "").strip()[:500] or (
            "Me photo eke thiyena dewal wisthara karanna: monawada "
            "penne, text ekak thiyenawanam eka kiyawanna.")
        messages = [
            {"role": "system", "content": system_prompt("singlish")},
            {"role": "user", "content": [
                {"type": "text", "text": ask},
                {"type": "image_url", "image_url": {
                    "url": "data:%s;base64,%s" % (
                        mime,
                        base64.b64encode(data).decode("ascii"))}},
            ]},
        ]
        message = self._completion(
            messages, max_tokens=700, lang="singlish",
            reasoning="minimal", use_tools=False)
        return self._content_or_unavailable(message, "singlish")

    def generate_raw(self, messages, max_tokens=800,
                     lang="singlish", reasoning="low"):
        """One completion for caller-built messages (proposals).

        No tools here: proposal generation must return plain
        JSON text. Same key/error handling as chat; raises
        ModelUnavailable in the user's language on any failure.
        """
        message = self._completion(
            messages, max_tokens=max_tokens, lang=lang,
            reasoning=reasoning, use_tools=False)
        return self._content_or_unavailable(message, lang,
                                            clean=False)

    def _completion(self, messages, max_tokens=800,
                    lang="singlish", reasoning="low",
                    use_tools=False):
        """One chat completion; returns the assistant message dict."""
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
        if use_tools:
            # Stage 1: brain decides when a tool is needed.
            payload["tools"] = tools.TOOL_DEFINITIONS
            payload["tool_choice"] = "auto"
        model_name = self._model_name()
        if model_name.startswith("openai/gpt-oss"):
            payload["reasoning_effort"] = "low"
        elif "gemini" in model_name or \
                "generativelanguage" in self._base():
            # Gemini via OpenAI-compat maps reasoning_effort to
            # thinking level; flash-lite supports "minimal"
            # (near-zero thinking). Chat uses minimal, code
            # proposals keep "low" for quality. Never combine
            # with thinking_config (validation error).
            payload["reasoning_effort"] = reasoning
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
            message = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError):
            message = None
        if not isinstance(message, dict):
            unavailable(
                lang,
                "API එකෙන් ආපු උත්තරය කියවන්න බැරි වුණා.",
                "API eken apu uththaraya kiyawanna bari una.",
                "Could not read the API reply.",
            )
        return message


class DeepSeekModel(ApiModel):
    name = "deepseek"
    default_base = "https://api.deepseek.com"
    default_model = "deepseek-chat"
