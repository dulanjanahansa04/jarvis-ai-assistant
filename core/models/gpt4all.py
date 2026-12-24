"""GPT4All adapter (optional, offline).

Note from Dulanjan's chats: the GPT4All GUI would not run on his
Windows 7 PC (DLL errors) - this adapter uses the Python library only,
no GUI. To use it:
  pip install gpt4all
  set JARVIS_MODEL=gpt4all
  set JARVIS_GPT4ALL_MODEL=<path to your .gguf model file>
Nothing is downloaded automatically.
"""

import os
from pathlib import Path

from core.language import system_prompt
from core.models.base import ModelAdapter, unavailable


class Gpt4AllModel(ModelAdapter):
    name = "gpt4all"

    def _model_path(self):
        return os.environ.get("JARVIS_GPT4ALL_MODEL", "").strip()

    def status(self):
        path = self._model_path()
        if not path:
            return "not set up: JARVIS_GPT4ALL_MODEL path is empty"
        if not Path(path).exists():
            return "model file not found: %s" % path
        try:
            import gpt4all  # noqa: F401
        except Exception:
            return "gpt4all library not installed (pip install gpt4all)"
        return "ready (offline)"

    def generate(self, text, lang):
        path = self._model_path()
        if not path or not Path(path).exists():
            unavailable(
                lang,
                "GPT4All model file එක හම්බවුණේ නැහැ. "
                "JARVIS_GPT4ALL_MODEL වල හරි path එක දාන්න.",
                "GPT4All model file eka hambune na. "
                "JARVIS_GPT4ALL_MODEL wala hari path eka danna.",
                "GPT4All model file not found. Set "
                "JARVIS_GPT4ALL_MODEL to its path.",
            )
        try:
            from gpt4all import GPT4All
        except Exception:
            unavailable(
                lang,
                "GPT4All library එක install වෙලා නැහැ. 'pip "
                "install gpt4all' කරන්න. Windows 7 වල GUI එක "
                "වැඩ නොකළත් Python library එක වෙනමයි.",
                "GPT4All library eka install wela na. 'pip install "
                "gpt4all' karanna. Windows 7 wala GUI eka wada "
                "nokarath Python library eka wenamai.",
                "The gpt4all library is not installed. Run "
                "'pip install gpt4all'.",
            )
        if not hasattr(self, "_model"):
            folder = str(Path(path).parent)
            self._model = GPT4All(Path(path).name, model_path=folder,
                                  allow_download=False)
        prompt = "%s\nUser: %s\nJARVIS:" % (system_prompt(lang), text)
        return self._model.generate(prompt, max_tokens=300).strip()
