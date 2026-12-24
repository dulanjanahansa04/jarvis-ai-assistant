"""The swappable model interface - Dulanjan's modular design.

The core never talks to a specific AI model. It talks to this
interface, and JARVIS_MODEL chooses which adapter sits behind it:

  JARVIS_MODEL=rule      (default) offline Sinhala rule brain.
                         No API key, no download, always works.
  JARVIS_MODEL=rwkv      local RWKV-LM file (see core/models/rwkv.py)
  JARVIS_MODEL=gpt4all   local GPT4All .gguf (core/models/gpt4all.py)
  JARVIS_MODEL=deepseek  DeepSeek API, your key in JARVIS_API_KEY
  JARVIS_MODEL=api       any OpenAI-compatible API

If the chosen model is missing/broken, JARVIS explains in Sinhala
and answers with the rule brain instead of crashing - the exact
opposite of the old 404/DLL dead ends.
"""

import os

from core import brain
from core.models.base import ModelUnavailable
from core.models.rule import RuleModel

_cache = {}


def _build(name):
    if name == "rwkv":
        from core.models.rwkv import RwkvModel
        return RwkvModel()
    if name == "gpt4all":
        from core.models.gpt4all import Gpt4AllModel
        return Gpt4AllModel()
    if name == "deepseek":
        from core.models.api import DeepSeekModel
        return DeepSeekModel()
    if name == "api":
        from core.models.api import ApiModel
        return ApiModel()
    return RuleModel()


def current_name():
    return os.environ.get("JARVIS_MODEL", "rule").strip().lower() or "rule"


def get_model():
    name = current_name()
    if name not in _cache:
        _cache[name] = _build(name)
    return _cache[name]


def status():
    model = get_model()
    try:
        return "%s - %s" % (model.name, model.status())
    except Exception:  # status must never crash JARVIS
        return "%s - status unknown" % model.name


def generate(text, lang):
    """Reply via the chosen model, falling back to the rule brain."""
    model = get_model()
    if isinstance(model, RuleModel):
        return model.generate(text, lang)
    try:
        reply = model.generate(text, lang)
        if reply:
            return reply
        raise ModelUnavailable("")
    except ModelUnavailable as exc:
        note = str(exc).strip()
        answer = brain.reply(text, lang) or brain.fallback(text, lang)
        return (note + "\n" + answer) if note else answer
    except Exception:  # a broken adapter must never crash the core
        return brain.reply(text, lang) or brain.fallback(text, lang)
