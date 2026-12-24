"""API model adapter (optional, needs internet + your own key).

Works with any OpenAI-compatible chat API (DeepSeek included).
Setup, secrets ONLY in environment variables - never in code, never
in this repository, never in chat:
  set JARVIS_MODEL=api            (or deepseek)
  set JARVIS_API_KEY=<your key>   (cloud: set it in cloud settings)
  set JARVIS_API_BASE=https://api.deepseek.com   (optional)
  set JARVIS_API_MODEL=deepseek-chat              (optional)

If the key is missing or the network fails, JARVIS says so in
Sinhala and falls back to the offline rule brain. The key is never
printed or logged.
"""

import json
import os
import urllib.error
import urllib.request

from core.language import system_prompt
from core.models.base import ModelAdapter, unavailable


class ApiModel(ModelAdapter):
    name = "api"
    default_base = "https://api.openai.com/v1"
    default_model = "gpt-4o-mini"

    def _key(self):
        return os.environ.get("JARVIS_API_KEY", "").strip()

    def _base(self):
        return os.environ.get("JARVIS_API_BASE", self.default_base).rstrip("/")

    def _model_name(self):
        return os.environ.get("JARVIS_API_MODEL", self.default_model)

    def status(self):
        if not self._key():
            return "not set up: JARVIS_API_KEY is empty (offline brain used)"
        return "ready (%s, needs internet)" % self._model_name()

    def generate(self, text, lang):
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
        payload = json.dumps({
            "model": self._model_name(),
            "messages": [
                {"role": "system", "content": system_prompt(lang)},
                {"role": "user", "content": text},
            ],
        }).encode("utf-8")
        request = urllib.request.Request(
            self._base() + "/chat/completions",
            data=payload,
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + key},
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                data = json.loads(response.read().decode("utf-8"))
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
            return data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError, AttributeError):
            unavailable(
                lang,
                "API එකෙන් ආපු උත්තරය කියවන්න බැරි වුණා.",
                "API eken apu uththaraya kiyawanna bari una.",
                "Could not read the API reply.",
            )


class DeepSeekModel(ApiModel):
    name = "deepseek"
    default_base = "https://api.deepseek.com"
    default_model = "deepseek-chat"
