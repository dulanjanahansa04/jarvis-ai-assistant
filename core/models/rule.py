"""Default model: the offline rule-based brain. Always works."""

from core import brain
from core.models.base import ModelAdapter


class RuleModel(ModelAdapter):
    name = "rule (offline Sinhala brain)"

    def status(self):
        return "ready - no API key, no download, works offline"

    def generate(self, text, lang):
        return brain.reply(text, lang) or brain.fallback(text, lang)
