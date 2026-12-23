"""JARVIS web server - reach the same JARVIS from other devices.

Run locally:
    python server.py

Then from this computer:
    curl http://127.0.0.1:8765/health
    curl -X POST http://127.0.0.1:8765/command -d '{"message": "time"}'

Security:
- Binds to 127.0.0.1 (this computer only) by default.
- To reach it from other devices you must set a token and bind wider:
      JARVIS_TOKEN=choose-a-long-secret python server.py --host 0.0.0.0
  Requests then need header:  Authorization: Bearer <token>
- Never expose it to the public internet without HTTPS in front of it.
  A private network (e.g. Tailscale) or a properly secured cloud
  deployment is the safe way to reach JARVIS from anywhere.
"""

import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from core.engine import respond

TOKEN = os.environ.get("JARVIS_TOKEN", "")


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self) -> bool:
        if not TOKEN:
            return True  # localhost-only mode; see --host guard in main()
        return self.headers.get("Authorization", "") == f"Bearer {TOKEN}"

    def do_GET(self):  # noqa: N802 - http.server naming
        if self.path == "/health":
            self._send_json(200, {"status": "ok", "service": "jarvis"})
        elif self.path in {"/", "/index.html"}:
            page = Path(__file__).resolve().parent / "web" / "index.html"
            try:
                body = page.read_bytes()
            except OSError:
                self._send_json(500, {"error": "web page missing"})
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self):  # noqa: N802 - http.server naming
        if self.path != "/command":
            self._send_json(404, {"error": "not found"})
            return
        if not self._authorized():
            self._send_json(401, {"error": "unauthorized"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(length) or b"{}")
            message = str(data.get("message", ""))
        except (ValueError, json.JSONDecodeError):
            self._send_json(400, {"error": "send JSON like {\"message\": \"time\"}"})
            return
        self._send_json(200, {"reply": respond(message)})

    def log_message(self, *args):  # keep the terminal quiet
        pass


def main() -> None:
    parser = argparse.ArgumentParser(description="JARVIS web server")
    # Cloud hosts set PORT and expect the app on all interfaces.
    cloud_port = os.environ.get("PORT")
    parser.add_argument("--host", default="0.0.0.0" if cloud_port else "127.0.0.1")
    parser.add_argument("--port", type=int, default=int(cloud_port or 8765))
    args = parser.parse_args()

    if args.host not in {"127.0.0.1", "localhost"} and not TOKEN:
        raise SystemExit(
            "Refusing to listen beyond this computer without JARVIS_TOKEN set."
        )
    server = HTTPServer((args.host, args.port), Handler)
    print(f"JARVIS server on http://{args.host}:{args.port} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
