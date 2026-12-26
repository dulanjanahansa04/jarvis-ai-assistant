#!/usr/bin/env python3
"""JARVIS Kali agent - runs on Dulanjan's Kali computer (Sri Lanka).

Outbound only: this agent polls the JARVIS server over HTTPS and
picks up jobs Dulanjan has APPROVED on his phone. Nothing connects
IN to this computer, no ports are opened, and a job that Dulanjan
has not approved is never handed out by the server.

Safety (defense in depth - the server checks too, this agent
checks AGAIN before running anything):
- Allowlisted tools only: ping, dns_lookup, whois, nmap_scan
  (private home network only), system_info.
- No arbitrary shell, no exploit/password/brute-force tools.
- Arguments are validated and passed as subprocess argument
  lists - never through a shell.
- Every run has a timeout and capped output.

Install (see README section 5g for Singlish steps):
    export JARVIS_URL=https://jarvis-ai-assistant-4pst.onrender.com
    export JARVIS_KALI_TOKEN=<token Dulanjan gives you privately>
    python3 kali_agent.py

Test without the server:  python3 kali_agent.py --test
One poll only:            python3 kali_agent.py --once
Standard library only, Python 3.8+.
"""

import argparse
import ipaddress
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

POLL_SECONDS = 15
HTTP_TIMEOUT = 20
MAX_OUTPUT = 8000

ALLOWED_TOOLS = {"ping", "dns_lookup", "whois", "nmap_scan",
                 "system_info"}
_HOST_RE = re.compile(
    r"^(?=.{1,253}$)([a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)"
    r"(\.[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*$")
_DOMAIN_RE = re.compile(
    r"^(?=.{4,253}$)([a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+"
    r"[a-zA-Z]{2,}$")


class AgentError(Exception):
    """Refused/failed job; message goes back to JARVIS chat."""


# --- validation (repeated here on purpose) --------------------------------

def validate(tool, target):
    if tool not in ALLOWED_TOOLS:
        raise AgentError(
            "Tool eka allow karala na: %s. Shell/exploit/password "
            "tools run karanne na." % tool)
    target = str(target or "").strip()[:253]
    if tool == "system_info":
        return ""
    if not target:
        raise AgentError("%s ekata target ekak one." % tool)
    if tool == "nmap_scan":
        try:
            network = ipaddress.ip_network(target, strict=False)
        except ValueError:
            raise AgentError("Nmap target eka IP/network ekak newei.")
        if not (network.is_private or network.is_loopback
                or network.is_link_local):
            raise AgentError(
                "Nmap scan eka private gedara network ekata "
                "witharai. Public IP scan karanne na.")
        if network.num_addresses > 256:
            raise AgentError("Network eka godak lokui (max /24).")
        return str(network)
    if tool == "whois":
        if not _DOMAIN_RE.match(target):
            raise AgentError("Whois target eka domain ekak wenna one.")
        return target.lower()
    try:
        ipaddress.ip_address(target)
        return target
    except ValueError:
        pass
    if not _HOST_RE.match(target):
        raise AgentError("Target eka hari na: %r" % target)
    return target.lower()


def _run(argv, timeout):
    """Run an allowlisted command: argument list, never a shell."""
    exe = shutil.which(argv[0])
    if not exe:
        raise AgentError(
            "%s me computer eke install wela na. Kali eke "
            "'sudo apt install %s' karala ayeth try karanna."
            % (argv[0], argv[0]))
    try:
        done = subprocess.run(
            [exe] + argv[1:], shell=False, timeout=timeout,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            universal_newlines=True)
    except subprocess.TimeoutExpired:
        raise AgentError("%s timeout una (thathpara %d)."
                         % (argv[0], timeout))
    output = (done.stdout or "").strip()
    return output[:MAX_OUTPUT] or "(output ekak awe na)"


# --- the five allowlisted tools --------------------------------------------

def tool_ping(target):
    return _run(["ping", "-c", "4", "-W", "2", target], timeout=20)


def tool_dns_lookup(target):
    try:
        name, aliases, addresses = socket.gethostbyname_ex(target)
    except (socket.gaierror, UnicodeError) as exc:
        raise AgentError("DNS hoyaganna bari una: %s" % exc)
    lines = ["Host: %s" % name,
             "IP: %s" % ", ".join(addresses)]
    if aliases:
        lines.append("Aliases: %s" % ", ".join(aliases))
    return "\n".join(lines)


def tool_whois(target):
    if shutil.which("whois"):
        return _run(["whois", target], timeout=30)
    # Fallback: ask a whois server directly (port 43, read-only).
    try:
        with socket.create_connection(
                ("whois.iana.org", 43), timeout=10) as sock:
            sock.sendall((target + "\r\n").encode("ascii"))
            chunks = []
            while True:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                chunks.append(chunk)
                if sum(len(c) for c in chunks) > MAX_OUTPUT:
                    break
    except OSError as exc:
        raise AgentError("Whois hoyaganna bari una: %s" % exc)
    text = b"".join(chunks).decode("utf-8", "replace").strip()
    return text[:MAX_OUTPUT] or "(whois wisthara awe na)"


def tool_nmap_scan(target):
    # Own-network discovery + common ports only. No scripts (-sC),
    # no OS detection, no aggressive timing: a gentle home scan.
    return _run(["nmap", "-T3", "--top-ports", "20", target],
                timeout=180)


def tool_system_info(target):
    lines = [
        "Hostname: %s" % socket.gethostname(),
        "OS: %s %s" % (platform.system(), platform.release()),
        "Machine: %s" % platform.machine(),
        "Python: %s" % platform.python_version(),
    ]
    try:
        with open("/proc/uptime") as handle:
            seconds = float(handle.read().split()[0])
        lines.append("Uptime: paya %.1f" % (seconds / 3600.0))
    except (OSError, ValueError, IndexError):
        pass
    try:
        info = {}
        with open("/proc/meminfo") as handle:
            for line in handle:
                key, _, rest = line.partition(":")
                info[key.strip()] = rest.strip()
        if "MemTotal" in info:
            lines.append("RAM total: %s" % info["MemTotal"])
        if "MemAvailable" in info:
            lines.append("RAM available: %s" % info["MemAvailable"])
    except OSError:
        pass
    try:
        usage = shutil.disk_usage("/")
        lines.append("Disk free: %.1f GB / %.1f GB"
                     % (usage.free / 1e9, usage.total / 1e9))
    except OSError:
        pass
    try:
        lines.append("Local IP: %s" % socket.gethostbyname(
            socket.gethostname()))
    except (socket.gaierror, UnicodeError):
        pass
    return "\n".join(lines)


_HANDLERS = {
    "ping": tool_ping,
    "dns_lookup": tool_dns_lookup,
    "whois": tool_whois,
    "nmap_scan": tool_nmap_scan,
    "system_info": tool_system_info,
}


def execute(tool, target):
    """Validate, then run one allowlisted tool. Returns output."""
    cleaned = validate(tool, target)
    return _HANDLERS[tool](cleaned)[:MAX_OUTPUT]


# --- server talk (outbound HTTPS polling) ----------------------------------

def _config():
    url = os.environ.get("JARVIS_URL", "").strip().rstrip("/")
    token = (os.environ.get("JARVIS_KALI_TOKEN", "").strip()
             or os.environ.get("JARVIS_TOKEN", "").strip())
    return url, token


def _post(url, token, path, payload):
    request = urllib.request.Request(
        url + path,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + token,
                 "User-Agent": "jarvis-kali-agent"})
    with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8") or "{}")


def poll_once(url, token, agent_name):
    """One poll: run an approved job if one is waiting."""
    data = _post(url, token, "/api/kali/agent/poll",
                 {"agent": agent_name})
    job = data.get("job")
    if not job:
        return False
    print("Kali job #%s: %s %s (Dulanjan approve karala)"
          % (job.get("id"), job.get("tool"), job.get("target") or ""))
    try:
        output = execute(job.get("tool"), job.get("target"))
        ok = True
    except AgentError as exc:
        output, ok = str(exc), False
    except Exception as exc:  # noqa: BLE001 - report, never crash loop
        output, ok = "Agent error: %s" % type(exc).__name__, False
    _post(url, token, "/api/kali/agent/result",
          {"job_id": job.get("id"), "ok": ok, "output": output})
    print("Result eka JARVIS ta yawwa (%s)." % ("hari" if ok else "fail"))
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="JARVIS Kali agent (approval-gated, outbound)")
    parser.add_argument("--once", action="store_true",
                        help="poll ekak witharai karala nawathinna")
    parser.add_argument("--test", action="store_true",
                        help="server nathuwa system_info test karanna")
    parser.add_argument("--interval", type=int, default=POLL_SECONDS,
                        help="poll athara thathpara (default 15)")
    args = parser.parse_args(argv)

    if args.test:
        print(execute("system_info", ""))
        print("\nAgent eka wada. Dan JARVIS_URL saha "
              "JARVIS_KALI_TOKEN set karala run karanna.")
        return 0

    url, token = _config()
    if not url or not token:
        print("JARVIS_URL saha JARVIS_KALI_TOKEN environment "
              "variable widihata danna one. Token eka chat eke "
              "yawanna epa, code eketh danna epa.",
              file=sys.stderr)
        return 2
    agent_name = socket.gethostname() or "kali"
    print("JARVIS Kali agent patan gaththa: %s" % url)
    print("Dulanjan approve karapu jobs witharai run wenne. "
          "Nawaththanna Ctrl+C.")
    failures = 0
    while True:
        try:
            poll_once(url, token, agent_name)
            failures = 0
        except urllib.error.HTTPError as exc:
            failures += 1
            print("Server error HTTP %d (token eka hari da balanna)."
                  % exc.code, file=sys.stderr)
        except (urllib.error.URLError, OSError, ValueError) as exc:
            failures += 1
            print("JARVIS server ekata connect wenna bari una: %s"
                  % type(exc).__name__, file=sys.stderr)
        if args.once:
            return 0 if failures == 0 else 1
        # Gentle backoff when the server/computer network is down.
        time.sleep(min(args.interval * (2 ** min(failures, 4)), 300))


if __name__ == "__main__":
    sys.exit(main())
