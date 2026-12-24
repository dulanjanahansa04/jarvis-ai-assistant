"""RWKV-LM adapter (optional, offline).

Dulanjan's first JARVIS brain was RWKV 169M on Windows 7. To use it:
  pip install rwkv
  set JARVIS_MODEL=rwkv
  set JARVIS_RWKV_MODEL=<path to your .pth model file>
Nothing is downloaded automatically; if the library or model file is
missing, JARVIS explains in Sinhala and keeps using the rule brain.
"""

import os
from pathlib import Path

from core.language import system_prompt
from core.models.base import ModelAdapter, unavailable


class RwkvModel(ModelAdapter):
    name = "rwkv"

    def _model_path(self):
        return os.environ.get("JARVIS_RWKV_MODEL", "").strip()

    def status(self):
        path = self._model_path()
        if not path:
            return "not set up: JARVIS_RWKV_MODEL path is empty"
        if not Path(path).exists():
            return "model file not found: %s" % path
        try:
            import rwkv  # noqa: F401
        except Exception:
            return "rwkv library not installed (pip install rwkv)"
        return "ready (offline)"

    def generate(self, text, lang):
        path = self._model_path()
        if not path or not Path(path).exists():
            unavailable(
                lang,
                "RWKV model file එක හම්බවුණේ නැහැ. JARVIS_RWKV_MODEL "
                "වල හරි path එක දාන්න. එතකන් මම සාමාන්‍ය විදිහට "
                "වැඩ කරනවා.",
                "RWKV model file eka hambune na. JARVIS_RWKV_MODEL "
                "wala hari path eka danna. Ethakan mama samanya "
                "widihata wada karanawa.",
                "RWKV model file not found. Set JARVIS_RWKV_MODEL to "
                "its path. Until then I keep working normally.",
            )
        try:
            from rwkv.model import RWKV
            from rwkv.utils import PIPELINE
        except Exception:
            unavailable(
                lang,
                "RWKV library එක install වෙලා නැහැ. 'pip install "
                "rwkv' කරලා ආයෙත් try කරන්න.",
                "RWKV library eka install wela na. 'pip install "
                "rwkv' karala ayeth try karanna.",
                "The rwkv library is not installed. Run "
                "'pip install rwkv' and try again.",
            )
        if not hasattr(self, "_pipeline"):
            model = RWKV(model=path, strategy="cpu fp32")
            self._pipeline = PIPELINE(model, "rwkv_vocab_v20230424")
        prompt = "%s\nUser: %s\nJARVIS:" % (system_prompt(lang), text)
        out = self._pipeline.generate(
            prompt, token_count=200,
            args=self._pipeline.GEN_ARGS(temperature=0.7, top_p=0.9),
        )
        return out.strip().split("\nUser:")[0].strip()
