"""JARVIS web server - reach the same JARVIS from your phone anywhere.

Run locally:
    python server.py
Then open http://127.0.0.1:8765/ (phone chat page) or:
    curl http://127.0.0.1:8765/health
    curl -X POST http://127.0.0.1:8765/api/chat -d '{"message": "welawa"}'

Security / privacy:
- Binds to 127.0.0.1 (this computer only) by default.
- Beyond this computer it REFUSES to run without JARVIS_TOKEN.
  The token comes only from the environment - never from code:
      JARVIS_TOKEN=<long secret you invent> python server.py --host 0.0.0.0
  Requests then need header:  Authorization: Bearer <token>
- On cloud hosts (Render etc.) set JARVIS_TOKEN in the cloud
  settings yourself; never share it in chat or commit it.
- No telemetry, no tracking. Only your messages and JARVIS replies.
- WhatsApp door: GET/POST /webhook/whatsapp (Meta WhatsApp Cloud
  API). No JARVIS_TOKEN there - Meta cannot send it. Instead every
  POST must carry a valid X-Hub-Signature-256 (app secret) and only
  Dulanjan's allowlisted number ever gets a reply. See
  core/whatsapp.py and README section 5j.
"""

import argparse
import hmac
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from core import actions, documents, kali, photo, proposals, version, whatsapp
from core import memory as _memory
from core.models.base import ModelUnavailable
from core.engine import respond
from core.stt import SpeechUnavailable, transcribe_bytes

_MAX_BODY = 64 * 1024  # a chat message is small; reject anything huge
# A few seconds of phone audio (m4a/webm) is well under 200 KB.
_MAX_AUDIO = 2 * 1024 * 1024
# Meta webhook payloads are small JSON (media arrives as IDs).
_MAX_WEBHOOK = 256 * 1024


def _token():
    # Read at request time so tests/cloud settings always apply.
    return os.environ.get("JARVIS_TOKEN", "")


def _kali_token():
    # Separate agent token if set, so the Kali computer never
    # needs Dulanjan's main chat token. Falls back to JARVIS_TOKEN
    # for a simple first install. The agent token can ONLY poll
    # for approved jobs and post results - it can never approve.
    return os.environ.get("JARVIS_KALI_TOKEN", "").strip() or _token()


class Handler(BaseHTTPRequestHandler):
    server_version = "JARVIS"

    def _send_json(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_text(self, code, text):
        body = str(text).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self):
        token = _token()
        if not token:
            return True  # localhost-only mode; see --host guard in main()
        given = self.headers.get("Authorization", "")
        return hmac.compare_digest(given, "Bearer " + token)

    def _agent_authorized(self):
        token = _kali_token()
        if not token:
            return True  # localhost-only mode
        given = self.headers.get("Authorization", "")
        return hmac.compare_digest(given, "Bearer " + token)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        if length > _MAX_BODY:
            raise ValueError("too large")
        return json.loads(self.rfile.read(length) or b"{}")

    def do_GET(self):  # noqa: N802 - http.server naming
        path = self.path.split("?")[0]
        if path == "/webhook/whatsapp":
            # Meta's one-time webhook verification handshake.
            # Echoes hub.challenge only for the exact verify
            # token Dulanjan set in Meta + Render (never in code).
            query = self.path.split("?", 1)[1] if "?" in self.path \
                else ""
            params = {key: values[0] for key, values
                      in parse_qs(query).items() if values}
            status, body = whatsapp.verify_webhook(params)
            self._send_text(status, body)
        elif path == "/api/proposals":
            # Proposal cards for Dulanjan's approval (token required
            # whenever JARVIS_TOKEN is set, same as chat).
            if not self._authorized():
                self._send_json(401,
                                {"error": "unauthorized - token one"})
                return
            items = [proposals.public_view(p)
                     for p in proposals.all_proposals()]
            items.sort(key=lambda p: (p["status"] != "pending",
                                      -(p["id"] or 0)))
            self._send_json(200, {"proposals": items})
        elif path == "/api/kali/jobs":
            # Kali approval cards (main token only, like proposals).
            if not self._authorized():
                self._send_json(401,
                                {"error": "unauthorized - token one"})
                return
            items = [kali.public_view(j) for j in kali.all_jobs()]
            items.sort(key=lambda j: (j["status"] != "pending_approval",
                                      -(j["id"] or 0)))
            self._send_json(200, {"jobs": items,
                                  "agent": kali.agent_status()})
        elif path == "/api/documents":
            # Document cards (main token only, like proposals).
            if not self._authorized():
                self._send_json(401,
                                {"error": "unauthorized - token one"})
                return
            items = [documents.public_view(d)
                     for d in documents.all_documents()]
            items.sort(key=lambda d: -(d["id"] or 0))
            self._send_json(200, {"documents": items})
        elif path.startswith("/api/documents/"):
            # GET /api/documents/<id> - full document for the
            # download card. Token in header only, never in URL.
            if not self._authorized():
                self._send_json(401,
                                {"error": "unauthorized - token one"})
                return
            tail = path[len("/api/documents/"):]
            doc = (documents.get_document(int(tail))
                   if tail.isdigit() else None)
            if doc is None:
                self._send_json(404,
                                {"error": "document eka na"})
                return
            view = documents.public_view(doc, with_content=True)
            view["filename_txt"] = documents.filename(doc, "txt")
            view["filename_md"] = documents.filename(doc, "md")
            self._send_json(200, {"document": view})
        elif path == "/api/actions":
            # Stage 3 action cards (main token only). Content
            # included so the card can show/copy the draft;
            # approving never publishes/sends anything.
            if not self._authorized():
                self._send_json(401,
                                {"error": "unauthorized - token one"})
                return
            items = [actions.public_view(a, with_content=True)
                     for a in actions.all_actions()]
            items.sort(key=lambda a: (
                a["status"] not in ("pending_approval",
                                    "approved_ready"),
                -(a["id"] or 0)))
            for item in items:
                act = actions.get_action(item["id"])
                item["copy_text"] = actions.copy_text(act)
                item["filename_txt"] = actions.filename(act, "txt")
                item["filename_md"] = actions.filename(act, "md")
            self._send_json(200, {"actions": items})
        elif path == "/health":
            self._send_json(200, {"status": "ok", "service": "jarvis"})
        elif path in {"/", "/index.html"}:
            page = Path(__file__).resolve().parent / "web" / "index.html"
            try:
                body = (page.read_text(encoding="utf-8")
                        .replace("__JARVIS_VERSION__", version.VERSION)
                        .replace("__JARVIS_UPDATED__", version.UPDATED)
                        .encode("utf-8"))
            except OSError:
                self._send_json(500, {"error": "web page missing"})
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self):  # noqa: N802 - http.server naming
        path = self.path.split("?")[0]
        if path == "/webhook/whatsapp":
            self._whatsapp_webhook()
            return
        # Dulanjan's approval buttons: /api/proposals/<id>/approve|reject
        parts = path.strip("/").split("/")
        is_proposal_action = (
            len(parts) == 4 and parts[0] == "api"
            and parts[1] == "proposals" and parts[2].isdigit()
            and parts[3] in {"approve", "reject"})
        is_kali_action = (
            len(parts) == 5 and parts[0] == "api"
            and parts[1] == "kali" and parts[2] == "jobs"
            and parts[3].isdigit()
            and parts[4] in {"approve", "reject"})
        is_action_action = (
            len(parts) == 4 and parts[0] == "api"
            and parts[1] == "actions" and parts[2].isdigit()
            and parts[3] in {"approve", "reject"})
        is_agent_action = path in {"/api/kali/agent/poll",
                                   "/api/kali/agent/result"}
        if path not in {"/command", "/api/chat", "/api/transcribe", "/api/photo"} \
                and not is_proposal_action and not is_kali_action \
                and not is_action_action and not is_agent_action:
            self._send_json(404, {"error": "not found"})
            return
        # Agent endpoints accept the (separate) Kali token; every
        # approval/chat endpoint needs Dulanjan's main token, so a
        # leaked agent token can never approve its own jobs.
        authorized = (self._agent_authorized() if is_agent_action
                      else self._authorized())
        if not authorized:
            self._send_json(401, {"error": "unauthorized - token one"})
            return
        if is_agent_action:
            self._kali_agent(path)
            return
        if is_kali_action:
            job_id = int(parts[3])
            if parts[4] == "approve":
                reply = kali.approve_job(job_id)
            else:
                reply = kali.reject_job(job_id)
            job = kali.get_job(job_id)
            self._send_json(200, {
                "reply": reply,
                "job": kali.public_view(job) if job else None,
            })
            return
        if is_action_action:
            action_id = int(parts[2])
            if parts[3] == "approve":
                reply = actions.approve_action(action_id)
            else:
                reply = actions.reject_action(action_id)
            action = actions.get_action(action_id)
            view = (actions.public_view(action, with_content=True)
                    if action else None)
            if view:
                view["copy_text"] = actions.copy_text(action)
                view["filename_txt"] = actions.filename(action, "txt")
                view["filename_md"] = actions.filename(action, "md")
            self._send_json(200, {"reply": reply, "action": view})
            return
        if is_proposal_action:
            proposal_id = int(parts[2])
            if parts[3] == "approve":
                reply = proposals.approve_proposal(proposal_id)
            else:
                reply = proposals.reject_proposal(proposal_id)
            proposal = proposals.get_proposal(proposal_id)
            self._send_json(200, {
                "reply": reply,
                "proposal": (proposals.public_view(proposal)
                             if proposal else None),
            })
            return
        if path == "/api/transcribe":
            self._transcribe()
            return
        if path == "/api/photo":
            self._photo()
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length > _MAX_BODY:
                self._send_json(413, {"error": "message too large"})
                return
            data = json.loads(self.rfile.read(length) or b"{}")
            message = str(data.get("message", ""))
        except (ValueError, json.JSONDecodeError):
            self._send_json(
                400, {"error": 'send JSON like {"message": "welawa"}'})
            return
        self._send_json(200, {"reply": respond(message)})

    def _whatsapp_webhook(self):
        """POST /webhook/whatsapp - Meta delivers Dulanjan's
        WhatsApp messages here.

        No JARVIS_TOKEN (Meta cannot send it): trust comes from
        the X-Hub-Signature-256 HMAC over the raw body, checked
        before any JSON parsing. Fail closed when the app secret
        is not configured. Ack 200 fast and answer in a thread -
        the brain can take seconds and Meta retries slow webhooks
        (message-ID dedupe in core/whatsapp.py covers retries).
        Only Dulanjan's allowlisted number is ever answered.
        """
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            length = 0
        if length <= 0 or length > _MAX_WEBHOOK:
            self._send_json(413, {"error": "payload too large"})
            return
        raw = self.rfile.read(length)
        if not whatsapp.app_secret():
            self._send_json(503,
                            {"error": "whatsapp not configured"})
            return
        signature = self.headers.get("X-Hub-Signature-256", "")
        if not whatsapp.valid_signature(raw, signature):
            print("whatsapp bad signature", flush=True)
            self._send_json(403, {"error": "bad signature"})
            return
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._send_json(400, {"error": "send JSON"})
            return
        print("whatsapp webhook received", flush=True)
        threading.Thread(
            target=whatsapp.process_payload,
            args=(payload, respond), daemon=True).start()
        self._send_json(200, {"status": "ok"})

    def _kali_agent(self, path):
        """Kali agent poll/result. Outbound-only from Sri Lanka:
        the agent asks for approved work; nothing connects IN to
        that computer, and pending jobs are never handed out."""
        try:
            data = self._read_json()
        except (ValueError, json.JSONDecodeError):
            self._send_json(400, {"error": "send JSON"})
            return
        if path.endswith("/poll"):
            job = kali.poll_job(str(data.get("agent", "kali")))
            self._send_json(200, {
                "job": ({"id": job["id"], "tool": job["tool"],
                         "target": job["target"]} if job else None)})
            return
        try:
            job_id = int(data.get("job_id"))
        except (TypeError, ValueError):
            self._send_json(400, {"error": "job_id one"})
            return
        job = kali.submit_result(job_id, bool(data.get("ok")),
                                 data.get("output", ""))
        if job is None:
            self._send_json(409, {
                "error": "job eka running state eke na"})
            return
        self._send_json(200, {"job": kali.public_view(job)})

    def _transcribe(self):
        """POST /api/transcribe - raw audio bytes in, {"text"} out.

        The phone records the command (browser speech recognition is
        unreliable on iPhone Safari) and uploads it here. Audio is
        transcribed in memory and never stored.
        """
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            length = 0
        if length <= 0:
            self._send_json(400, {
                "error": "Audio ekak ahuwe na. Ayeth katha karanna."})
            return
        if length > _MAX_AUDIO:
            self._send_json(413, {
                "error": "Audio eka wadiya lokui. Keti command ekak "
                         "kiyanna."})
            return
        data = self.rfile.read(length)
        try:
            text, language = transcribe_bytes(data)
        except SpeechUnavailable as exc:
            self._send_json(503, {"error": str(exc)})
            return
        self._send_json(200, {"text": text, "language": language})

    def _photo(self):
        """POST /api/photo - raw image bytes in, {"reply"} out.

        Token auth like chat (checked in do_POST). Type/size are
        validated in core/photo.py; the photo is described by
        the configured Gemini brain and never stored - only the
        description enters permanent history.
        """
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            length = 0
        if length <= 0:
            self._send_json(400, {
                "error": "Photo ekak ahuwe na. Ayeth photo ekak "
                         "select karanna."})
            return
        if length > photo.MAX_PHOTO_BYTES:
            self._send_json(413, {
                "error": "Photo eka wadiya lokui (4 MB walata "
                         "wadi). Podi photo ekak danna."})
            return
        data = self.rfile.read(length)
        question = self.headers.get("X-Photo-Question", "")
        try:
            reply = photo.describe_photo(
                data, self.headers.get("Content-Type", ""), question)
        except photo.PhotoError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        except ModelUnavailable as exc:
            self._send_json(503, {"error": str(exc)})
            return
        _memory.add_history("[photo ekak dunna]", reply)
        self._send_json(200, {"reply": reply})

    def log_message(self, *args):  # keep the terminal quiet, no tracking
        pass


def make_server(host, port):
    return ThreadingHTTPServer((host, port), Handler)


def main():
    parser = argparse.ArgumentParser(description="JARVIS web server")
    # Cloud hosts set PORT and expect the app on all interfaces.
    cloud_port = os.environ.get("PORT")
    parser.add_argument("--host",
                        default="0.0.0.0" if cloud_port else "127.0.0.1")
    parser.add_argument("--port", type=int,
                        default=int(cloud_port or 8765))
    args = parser.parse_args()

    if args.host not in {"127.0.0.1", "localhost"} and not _token():
        raise SystemExit(
            "Refusing to listen beyond this computer without "
            "JARVIS_TOKEN set. Token eka environment variable ekak "
            "widihata danna, code eke danna epa."
        )
    server = make_server(args.host, args.port)
    print("JARVIS server on http://%s:%d (Ctrl+C to stop)"
          % (args.host, args.port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
