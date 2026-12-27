"""WhatsApp door for JARVIS - Meta WhatsApp Cloud API webhook.

Dulanjan wants to talk to JARVIS from inside WhatsApp, the way he
talks to Rocky there. Meta does not allow a program inside a
personal WhatsApp account, so JARVIS gets its OWN WhatsApp number
through the official WhatsApp Cloud API: Dulanjan messages that
number, Meta sends the message to this webhook, JARVIS answers
through the same engine as the web chat, and the reply goes back
through the Graph API.

Security / privacy (fail closed everywhere):
- Secrets come ONLY from environment variables, never from code,
  never logged, never sent in chat:
    JARVIS_WHATSAPP_VERIFY_TOKEN   token Dulanjan invents; Meta
                                   echoes it back on webhook setup
    JARVIS_WHATSAPP_APP_SECRET     Meta app secret; every POST is
                                   checked against the
                                   X-Hub-Signature-256 HMAC
    JARVIS_WHATSAPP_ACCESS_TOKEN   token used to SEND replies
    JARVIS_WHATSAPP_PHONE_NUMBER_ID  JARVIS's WhatsApp number ID
    JARVIS_WHATSAPP_ALLOWLIST      Dulanjan's own number(s),
                                   comma separated, country code
                                   included (digits only is fine)
  Optional: JARVIS_WHATSAPP_GRAPH_VERSION (default "v23.0").
- No app secret configured -> every webhook POST is refused.
- Empty allowlist -> nobody gets a reply. Only Dulanjan's number
  is answered; anyone else messaging JARVIS's number is ignored
  silently (no reply, no hint that JARVIS is there).
- Message text/numbers are never logged here. The conversation
  itself goes through engine.respond(), so it lands in the same
  permanent history as web chat.
- Meta retries webhooks; message IDs are remembered (bounded,
  in memory) so a retry never gets a double reply.
"""

import hashlib
import hmac
import json
import os
import re
import threading
import urllib.error
import urllib.request
from collections import OrderedDict

# WhatsApp text messages cap at 4096 characters.
_MAX_TEXT = 4000
_GRAPH_HOST = "https://graph.facebook.com"
_DEFAULT_GRAPH_VERSION = "v23.0"
_SEND_TIMEOUT = 10  # seconds; a reply must not hang the webhook

_seen_ids = OrderedDict()  # message id -> True, oldest first
_seen_lock = threading.Lock()
_SEEN_LIMIT = 500


class WhatsAppNotConfigured(Exception):
    """A needed env var is missing. Message names the var only."""


class WhatsAppSendError(Exception):
    """Graph API refused/failed. Message carries status, no secret."""


def _env(name):
    # Read at request time so cloud settings/tests always apply.
    return os.environ.get(name, "").strip()


def verify_token():
    return _env("JARVIS_WHATSAPP_VERIFY_TOKEN")


def app_secret():
    return _env("JARVIS_WHATSAPP_APP_SECRET")


def access_token():
    return _env("JARVIS_WHATSAPP_ACCESS_TOKEN")


def phone_number_id():
    return _env("JARVIS_WHATSAPP_PHONE_NUMBER_ID")


def graph_version():
    version = _env("JARVIS_WHATSAPP_GRAPH_VERSION")
    # Only ever a plain version tag like "v23.0" in the URL path.
    if re.fullmatch(r"v\d+\.\d+", version or ""):
        return version
    return _DEFAULT_GRAPH_VERSION


def normalize_number(number):
    """Digits only, country code kept: '+971 50-123 4567' ->
    '971501234567', '00971501234567' -> '971501234567'."""
    digits = re.sub(r"\D", "", str(number or ""))
    if digits.startswith("00"):
        digits = digits[2:]
    return digits


def allowlist():
    raw = _env("JARVIS_WHATSAPP_ALLOWLIST")
    numbers = set()
    # Comma/semicolon/newline separated. Spaces and "+" inside one
    # number are fine ("+971 50 123 4567") - normalize_number
    # strips them, so never split on plain spaces here.
    for part in re.split(r"[,;\n]+", raw):
        normalized = normalize_number(part)
        if normalized:
            numbers.add(normalized)
    return numbers


def is_allowed(number):
    """Only Dulanjan. Empty allowlist = nobody (fail closed)."""
    allowed = allowlist()
    return bool(allowed) and normalize_number(number) in allowed


def status():
    """Diagnose line: what is set, never any value."""
    checks = (
        ("verify token", bool(verify_token())),
        ("app secret", bool(app_secret())),
        ("access token", bool(access_token())),
        ("phone number id", bool(phone_number_id())),
    )
    missing = [name for name, ok in checks if not ok]
    allowed = len(allowlist())
    if missing:
        return ("WhatsApp: thama connect karala na "
                "(missing: %s)" % ", ".join(missing))
    if not allowed:
        return ("WhatsApp: settings thiyenawa eth allowlist eka "
                "his - kawruth reply ganne na (Dulanjan ge number "
                "eka danna one)")
    return ("WhatsApp: connect wela thiyenawa "
            "(allowlist numbers: %d, Dulanjan ta witharai reply)"
            % allowed)


def verify_webhook(params):
    """Meta's one-time GET handshake.

    params: flat dict of query values (hub.mode, hub.verify_token,
    hub.challenge). Returns (http_status, body_text). The
    challenge is echoed back as plain text only when the mode is
    'subscribe' and the token matches exactly.
    """
    expected = verify_token()
    if not expected:
        return 503, "whatsapp not configured"
    given = str(params.get("hub.verify_token", ""))
    if params.get("hub.mode") != "subscribe" or not hmac.compare_digest(
            given, expected):
        return 403, "verification failed"
    return 200, str(params.get("hub.challenge", ""))


def valid_signature(raw_body, header):
    """Check X-Hub-Signature-256 over the RAW request body.

    Fail closed: no app secret, no header, or a malformed header
    all mean False. The comparison is constant-time.
    """
    secret = app_secret()
    if not secret or not header:
        return False
    header = header.strip()
    if not header.startswith("sha256="):
        return False
    given = header[len("sha256="):].strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", given or ""):
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body or b"",
                        hashlib.sha256).hexdigest()
    return hmac.compare_digest(given, expected)


def parse_messages(payload):
    """Pull incoming messages out of a webhook payload.

    Returns a list of {"from", "id", "type", "text"} dicts.
    Delivery/read receipts (value.statuses) and anything malformed
    are ignored - Meta sends those on the same webhook.
    """
    messages = []
    if not isinstance(payload, dict):
        return messages
    for entry in payload.get("entry") or []:
        if not isinstance(entry, dict):
            continue
        for change in entry.get("changes") or []:
            if not isinstance(change, dict):
                continue
            value = change.get("value") or {}
            if not isinstance(value, dict):
                continue
            for item in value.get("messages") or []:
                if not isinstance(item, dict):
                    continue
                sender = normalize_number(item.get("from", ""))
                if not sender:
                    continue
                text = ""
                body = item.get("text")
                if isinstance(body, dict):
                    text = str(body.get("body", ""))
                messages.append({
                    "from": sender,
                    "id": str(item.get("id", "")),
                    "type": str(item.get("type", "")),
                    "text": text,
                })
    return messages


def _already_seen(message_id):
    """True if this ID was handled before (Meta retry)."""
    if not message_id:
        return False
    with _seen_lock:
        if message_id in _seen_ids:
            return True
        _seen_ids[message_id] = True
        while len(_seen_ids) > _SEEN_LIMIT:
            _seen_ids.popitem(last=False)
    return False


def _chunks(text):
    """Split a long reply into WhatsApp-sized pieces, preferring
    to break at a newline or space near the limit."""
    text = str(text or "")
    if len(text) <= _MAX_TEXT:
        return [text] if text else []
    pieces = []
    while len(text) > _MAX_TEXT:
        cut = text.rfind("\n", 0, _MAX_TEXT)
        if cut < _MAX_TEXT // 2:
            cut = text.rfind(" ", 0, _MAX_TEXT)
        if cut < _MAX_TEXT // 2:
            cut = _MAX_TEXT
        pieces.append(text[:cut].rstrip())
        text = text[cut:].lstrip("\n ")
    if text:
        pieces.append(text)
    return pieces


def send_text(to, body):
    """Send one WhatsApp text reply via the Graph API.

    Raises WhatsAppNotConfigured / WhatsAppSendError with honest,
    secret-free messages. Returns how many message parts were sent.
    """
    token = access_token()
    sender_id = phone_number_id()
    if not token:
        raise WhatsAppNotConfigured(
            "JARVIS_WHATSAPP_ACCESS_TOKEN set karala na")
    if not sender_id:
        raise WhatsAppNotConfigured(
            "JARVIS_WHATSAPP_PHONE_NUMBER_ID set karala na")
    recipient = normalize_number(to)
    if not recipient:
        raise WhatsAppSendError("recipient number eka hari na")
    url = "%s/%s/%s/messages" % (
        _GRAPH_HOST, graph_version(), sender_id)
    sent = 0
    for piece in _chunks(body):
        payload = json.dumps({
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient,
            "type": "text",
            "text": {"preview_url": False, "body": piece},
        }).encode("utf-8")
        request = urllib.request.Request(
            url, data=payload, method="POST",
            headers={
                "Authorization": "Bearer " + token,
                "Content-Type": "application/json",
            })
        try:
            with urllib.request.urlopen(
                    request, timeout=_SEND_TIMEOUT) as response:
                response.read()
        except urllib.error.HTTPError as exc:
            # Status only - the error body can echo request data,
            # and the token must never reach a log or a reply.
            raise WhatsAppSendError(
                "WhatsApp reply eka yawanna bari una "
                "(Graph API status %d)" % exc.code)
        except (urllib.error.URLError, OSError):
            raise WhatsAppSendError(
                "WhatsApp reply eka yawanna bari una "
                "(internet/Graph API aulak)")
        sent += 1
    return sent


_NON_TEXT_REPLY = (
    "Mata thama WhatsApp eken photo/voice balanna ba Dulanjan. "
    "Text message ekak danna, mama reply karannam. Photo ekak "
    "balanna one nam web chat eke + button eken danna puluwan.")


def process_payload(payload, responder, sender=None):
    """Answer every allowed message in one webhook payload.

    responder(text) -> reply text (engine.respond in production).
    sender(to, body) defaults to send_text; tests inject a fake.
    Returns counts only - never numbers or message content.
    """
    if sender is None:
        sender = send_text
    summary = {"received": 0, "replied": 0,
               "ignored": 0, "duplicates": 0, "failed": 0}
    for message in parse_messages(payload):
        summary["received"] += 1
        if _already_seen(message["id"]):
            summary["duplicates"] += 1
            continue
        if not is_allowed(message["from"]):
            # Not Dulanjan: silence. No reply, no error, nothing
            # that tells a stranger JARVIS is behind this number.
            summary["ignored"] += 1
            continue
        if message["type"] == "text" and message["text"].strip():
            try:
                reply = responder(message["text"])
            except Exception:  # noqa: BLE001 - webhook must not die
                # engine.respond() already never raises; this is
                # belt-and-braces so one bad message cannot kill
                # the worker thread or leak a traceback to Meta.
                summary["failed"] += 1
                continue
        else:
            reply = _NON_TEXT_REPLY
        try:
            sender(message["from"], reply)
            summary["replied"] += 1
            print("whatsapp reply sent", flush=True)
        except (WhatsAppNotConfigured, WhatsAppSendError) as e:
            print("whatsapp reply failed:", e, flush=True)
            # The webhook still acks 200 to Meta (retrying will
            # not fix a missing token); diagnose shows the state.
            summary["failed"] += 1
    return summary
