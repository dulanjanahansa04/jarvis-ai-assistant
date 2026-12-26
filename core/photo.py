"""Photo reading: Dulanjan uploads a photo, JARVIS describes it.

The image is sent (in memory only, never stored) to the same
OpenAI-compatible API brain already configured for chat - live
that is Gemini (gemini-3.5-flash-lite), which can see images via
an image_url data URI. No new key, no new account. Without an
API key JARVIS says so honestly in Singlish instead of claiming
it can read the photo (the 2026-12-26 screenshot bug: it said
"ow puluwan" while no upload existed at all).
"""

from core.models.api import ApiModel
from core.models.base import ModelUnavailable

MAX_PHOTO_BYTES = 4 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp",
                 "image/gif"}


class PhotoError(Exception):
    """User-ready Singlish error (bad type/size/empty)."""


def _sniff(data):
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return None


def validate(data, content_type):
    """Return the real mime type or raise PhotoError (Singlish)."""
    if not data:
        raise PhotoError("Photo ekak ahuwe na. Ayeth photo ekak "
                         "select karanna.")
    if len(data) > MAX_PHOTO_BYTES:
        raise PhotoError("Photo eka wadiya lokui (4 MB walata wadi). "
                         "Podi photo ekak danna.")
    declared = (content_type or "").split(";")[0].strip().lower()
    actual = _sniff(data)
    if actual is None or declared not in ALLOWED_TYPES \
            or actual != declared:
        raise PhotoError("Me file eka photo ekak newei wage. "
                         "JPEG/PNG/WebP photo ekak danna.")
    return actual


def describe_photo(data, content_type, question=""):
    """Describe the photo in Singlish via the configured brain.

    Raises PhotoError for a bad upload and ModelUnavailable
    (honest, user-ready) when no API key/brain is configured.
    The photo itself is never saved - only the description
    enters conversation history (server does that).
    """
    mime = validate(data, content_type)
    return ApiModel().describe_image(data, mime, question)
