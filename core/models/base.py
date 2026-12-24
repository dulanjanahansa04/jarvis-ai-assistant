"""Shared base for model adapters."""

from core import language


class ModelUnavailable(Exception):
    """Raised with a user-ready message when a model cannot run."""


def unavailable(lang, si, singlish, en):
    raise ModelUnavailable(language.pick(lang, si, singlish, en))


class ModelAdapter(object):
    name = "base"

    def status(self):
        """Short human status, e.g. 'ready' or why not. Never raises."""
        return "unknown"

    def generate(self, text, lang):
        """Return a reply string, or raise ModelUnavailable."""
        raise NotImplementedError
