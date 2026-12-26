"""Kali agent job queue - JARVIS asks, Dulanjan approves, Kali runs.

Dulanjan's Kali Linux is on his computer in Sri Lanka (his brother
uses it), so JARVIS in the cloud cannot reach it directly - and
must not: no inbound ports are opened on that computer. Instead a
small agent (kali_agent.py, installed later on the Kali machine)
polls this server OUTBOUND over HTTPS and picks up jobs.

Safety, same rule as code proposals (2026-12-26): nothing runs
without Dulanjan's approval.

  1. The brain calls request_kali_tool(tool, target) - or Dulanjan
     asks in chat. That only stores a PENDING job and shows an
     approval card. Nothing has run.
  2. Dulanjan approves the card (or says "kali job 1 allow
     karanna"). Only then is the job runnable.
  3. The Kali agent polls, claims the oldest approved job, runs
     ONE allowlisted tool with validated arguments, and posts the
     result back. Chat/status then shows the real result.

Allowlist (deliberately small and safe): ping, dns_lookup, whois,
nmap_scan (OWN private network only - public targets are refused
here AND again on the agent), system_info. There is NO arbitrary
shell, NO exploit/password/brute-force tool, and arguments are
validated so shell metacharacters can never reach a command line
(the agent also uses subprocess argument lists, never a shell).

Jobs live in the same permanent memory document as facts/history/
proposals, so they survive cloud restarts and brain swaps.
"""

import ipaddress
import re
from datetime import datetime, timezone

from core import language, memory

MAX_JOBS_KEPT = 50
MAX_OUTPUT_CHARS = 8000
MAX_TARGET_LEN = 253
# Agent polls every ~15s; seen within 90s counts as online.
AGENT_ONLINE_SECONDS = 90

ALLOWED_TOOLS = {
    "ping": "Ping ekak yawala host eka online da, reply welawa "
            "kohomada balanna",
    "dns_lookup": "Domain ekaka IP address hoyanna (DNS)",
    "whois": "Domain ekaka whois wisthara balanna",
    "nmap_scan": "Oyage gedara network eke (private IP witharai) "
                 "device/port scan ekak",
    "system_info": "Kali computer eke system wisthara (OS, RAM, "
                   "disk, uptime)",
}

_HOST_RE = re.compile(
    r"^(?=.{1,253}$)([a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)"
    r"(\.[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*$")
_DOMAIN_RE = re.compile(
    r"^(?=.{4,253}$)([a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+"
    r"[a-zA-Z]{2,}$")


class KaliError(Exception):
    """Invalid job/tool; message is safe to show Dulanjan."""


def _stamp():
    try:
        from core import clock
        return clock.now().isoformat(timespec="seconds")
    except Exception:  # noqa: BLE001
        return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _fmt_stamp(value, lang=language.SINGLISH):
    """Human stamp for chat: '2026-12-27 02:15 (Dubai)'.

    Raw ISO ('2026-12-27T02:15:00+04:00') confused Dulanjan;
    never show the T/offset form in status text.
    """
    seen = _parse_stamp(value)
    if seen is None:
        return str(value or "")
    try:
        from core import clock
        tz = clock._tzinfo(clock.tz_name())
        if seen.tzinfo is not None and tz is not None:
            seen = seen.astimezone(tz)
        place = clock.place(lang)
    except Exception:  # noqa: BLE001
        place = "Dubai"
    return "%s (%s)" % (seen.strftime("%Y-%m-%d %H:%M"), place)


def _parse_stamp(value):
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


# --- validation (server side; the agent repeats it) ----------------------

def validate_target(tool, target):
    """Return the cleaned target or raise KaliError.

    This is the allowlist gate: unknown tools, shell characters,
    and (for nmap) any non-private target are refused before a
    job is even stored.
    """
    if tool not in ALLOWED_TOOLS:
        raise KaliError(
            "'%s' kiyana Kali tool eka allow karala na. Puluwan "
            "tools: %s. Shell command, exploit, password tools "
            "JARVIS haraha run karanna ba."
            % (tool, ", ".join(sorted(ALLOWED_TOOLS))))
    target = str(target or "").strip()[:MAX_TARGET_LEN]
    if tool == "system_info":
        return ""  # no target needed; ignore anything supplied
    if not target:
        raise KaliError("%s ekata target ekak one." % tool)
    if tool == "nmap_scan":
        return _validate_private_target(target)
    if tool == "whois":
        if not _DOMAIN_RE.match(target):
            raise KaliError(
                "Whois target eka domain ekak wenna one "
                "(udaharanayak: example.com).")
        return target.lower()
    # ping / dns_lookup: hostname or IP, nothing else.
    try:
        ipaddress.ip_address(target)
        return target
    except ValueError:
        pass
    if not _HOST_RE.match(target):
        raise KaliError(
            "Target eka hari na: %r (hostname ho IP ekak witharai "
            "puluwan)." % target)
    return target.lower()


def _validate_private_target(target):
    """nmap only ever scans Dulanjan's OWN private network."""
    try:
        network = ipaddress.ip_network(target, strict=False)
    except ValueError:
        raise KaliError(
            "Nmap target eka IP ekak ho podi network ekak wenna "
            "one (udaharanayak: 192.168.1.0/24).")
    if not (network.is_private or network.is_loopback
            or network.is_link_local):
        raise KaliError(
            "Nmap scan eka oyage gedara private network ekata "
            "witharai allow karanne. Public IP scan karanna ba.")
    if network.num_addresses > 256:
        raise KaliError(
            "Network eka godak lokui (max device 256, /24). "
            "Podi range ekak danna.")
    return str(network)


# --- storage (permanent memory document) ---------------------------------

def _jobs(data):
    return data.setdefault("kali_jobs", [])


def create_job(tool, target="", request=""):
    """Validate and store a PENDING job. Nothing runs yet."""
    tool = str(tool or "").strip().lower()
    cleaned = validate_target(tool, target)
    data = memory._load()
    jobs = _jobs(data)
    # Consistency: the same tool+target already pending/approved/
    # running is the SAME job - return it instead of stacking a
    # duplicate card Dulanjan then has to approve twice.
    for old in jobs:
        if isinstance(old, dict) and old.get("tool") == tool \
                and old.get("target") == cleaned and old.get(
                    "status") in ("pending_approval", "approved",
                                   "running"):
            return dict(old)
    new_id = max([j.get("id", 0) for j in jobs
                  if isinstance(j, dict)] + [0]) + 1
    job = {
        "id": new_id,
        "tool": tool,
        "target": cleaned,
        "request": str(request or "").strip()[:500],
        "status": "pending_approval",
        "created": _stamp(),
        "decided": "",
        "claimed": "",
        "finished": "",
        "ok": None,
        "output": "",
    }
    jobs.append(job)
    while len(jobs) > MAX_JOBS_KEPT:
        for i, old in enumerate(jobs):
            if old.get("status") not in ("pending_approval",
                                         "approved", "running"):
                jobs.pop(i)
                break
        else:
            break
    memory._save(data)
    stored = get_job(new_id)
    if stored is None:
        raise KaliError("Kali job eka save une na. Ayeth try karanna.")
    return stored


def all_jobs():
    return [dict(j) for j in memory._load().get("kali_jobs", [])
            if isinstance(j, dict)]


def get_job(job_id):
    for job in all_jobs():
        if job.get("id") == job_id:
            return job
    return None


def _update(job_id, **changes):
    data = memory._load()
    for job in _jobs(data):
        if isinstance(job, dict) and job.get("id") == job_id:
            job.update(changes)
            memory._save(data)
            return dict(job)
    return None


def public_view(job):
    return {key: job.get(key) for key in (
        "id", "tool", "target", "request", "status", "created",
        "decided", "claimed", "finished", "ok", "output")}


def agent_status():
    """Last-seen info for the Kali agent (online if polling)."""
    info = memory._load().get("kali_agent") or {}
    last_seen = info.get("last_seen", "")
    seen = _parse_stamp(last_seen)
    online = False
    if seen is not None:
        if seen.tzinfo is None:
            seen = seen.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc)
               - seen.astimezone(timezone.utc)).total_seconds()
        online = age <= AGENT_ONLINE_SECONDS
    return {"name": info.get("name", ""), "last_seen": last_seen,
            "online": online}


def _touch_agent(name):
    data = memory._load()
    data["kali_agent"] = {"name": str(name or "kali")[:60],
                          "last_seen": _stamp()}
    memory._save(data)
    return data


# --- Dulanjan's approval gate --------------------------------------------

def approve_job(job_id, lang=language.SINGLISH):
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    job = get_job(job_id)
    if job is None:
        return pick("ඒ අංකයේ Kali job එකක් නැහැ.",
                    "E ankaye Kali job ekak na.",
                    "There is no Kali job with that number.")
    if job.get("status") != "pending_approval":
        return pick(
            "Kali job #%d දැනටමත් %s." % (job_id, job.get("status")),
            "Kali job #%d danatamath %s." % (job_id, job.get("status")),
            "Kali job #%d is already %s." % (job_id, job.get("status")))
    # Re-validate at approval: stored data never bypasses the gate.
    try:
        cleaned = validate_target(job.get("tool"),
                                  job.get("target"))
        if cleaned != job.get("target"):
            # Stored target is not in validated form (tampered or
            # legacy): never approve a target different from the
            # one that was checked/shown.
            raise KaliError(
                "Target eka check karapu widiyata na (%r != %r)."
                % (job.get("target"), cleaned))
    except KaliError as exc:
        _update(job_id, status="rejected", decided=_stamp(),
                output=str(exc))
        return pick(
            "Kali job එක ආරක්ෂා check එකෙන් fail වුණා, run කළේ "
            "නැහැ: %s" % exc,
            "Kali job eka araksha check eken fail una, run kale "
            "na: %s" % exc,
            "The Kali job failed its safety check and was not "
            "run: %s" % exc)
    _update(job_id, status="approved", decided=_stamp())
    online = agent_status()["online"]
    note = pick(
        "Kali agent එක online, තත්පර කිහිපයකින් run වෙයි."
        if online else
        "Kali agent එක තවම online නැහැ; Lankawe computer එක on "
        "කරලා agent එක run කළාම මේක run වෙයි.",
        "Kali agent eka online, thathpara kihipayakin run wei."
        if online else
        "Kali agent eka thama online na; Lankawe computer eka on "
        "karala agent eka run kalama meka run wei.",
        "The Kali agent is online; it will run in a few seconds."
        if online else
        "The Kali agent is not online yet; it will run once the "
        "Sri Lanka computer is on and the agent is running.")
    return pick(
        "හරි, Kali job #%d (%s %s) approve කළා ✅ %s ඉවර වුණාම "
        "'kali jobs balanna' කියලා result එක බලන්න."
        % (job_id, job.get("tool"), job.get("target") or "", note),
        "Hari, Kali job #%d (%s %s) approve kala ✅ %s Iwara "
        "unama 'kali jobs balanna' kiyala result eka balanna."
        % (job_id, job.get("tool"), job.get("target") or "", note),
        "Approved Kali job #%d (%s %s) ✅ %s When it finishes, "
        "say 'kali jobs balanna' to see the result."
        % (job_id, job.get("tool"), job.get("target") or "", note))


def reject_job(job_id, lang=language.SINGLISH):
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    job = get_job(job_id)
    if job is None:
        return pick("ඒ අංකයේ Kali job එකක් නැහැ.",
                    "E ankaye Kali job ekak na.",
                    "There is no Kali job with that number.")
    if job.get("status") in ("running", "done", "failed"):
        return pick("Kali job #%d දැනටමත් %s." % (job_id,
                                                   job.get("status")),
                    "Kali job #%d danatamath %s." % (job_id,
                                                     job.get("status")),
                    "Kali job #%d is already %s."
                    % (job_id, job.get("status")))
    _update(job_id, status="rejected", decided=_stamp())
    return pick("හරි, Kali job #%d reject කළා. මුකුත් run වුණේ "
                "නැහැ." % job_id,
                "Hari, Kali job #%d reject kala. Mukuth run une na."
                % job_id,
                "Done, Kali job #%d rejected. Nothing was run."
                % job_id)


# --- agent side: poll (claim) + result -----------------------------------

def poll_job(agent_name="kali"):
    """Agent check-in. Returns the oldest APPROVED job or None.

    Claiming marks it running, so a second poll (or a second
    agent) can never run the same job twice. Pending jobs are
    never handed out - approval is the only way in.
    """
    data = _touch_agent(agent_name)
    for job in _jobs(data):
        if isinstance(job, dict) and job.get("status") == "approved":
            try:
                cleaned = validate_target(job.get("tool"),
                                          job.get("target"))
                if cleaned != job.get("target"):
                    raise KaliError(
                        "Target consistency check fail: %r != %r"
                        % (job.get("target"), cleaned))
            except KaliError as exc:
                job["status"] = "rejected"
                job["decided"] = _stamp()
                job["output"] = str(exc)
                memory._save(data)
                continue
            job["status"] = "running"
            job["claimed"] = _stamp()
            memory._save(data)
            return dict(job)
    return None


def submit_result(job_id, ok, output):
    """Agent posts a finished job's result. Returns job or None."""
    job = get_job(job_id)
    if job is None or job.get("status") != "running":
        return None
    return _update(
        job_id,
        status="done" if ok else "failed",
        ok=bool(ok),
        output=str(output or "")[:MAX_OUTPUT_CHARS],
        finished=_stamp())


# --- chat text -------------------------------------------------------------

def summary_text(job, lang=language.SINGLISH):
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    return pick(
        "Kali job #%d හැදුවා: %s %s\n%s\nමම තාම මුකුත් run කළේ "
        "නැහැ. Type කරන තැනට උඩින් තියෙන card එක බලලා "
        "Approve ✅ හරි Reject ❌ හරි ඔබන්න, නැත්නම් 'kali job "
        "%d allow karanna' / 'kali job %d epa' කියන්න."
        % (job["id"], job["tool"], job.get("target") or "",
           ALLOWED_TOOLS.get(job["tool"], ""), job["id"], job["id"]),
        "Kali job #%d haduwa: %s %s\n%s\nMama thama mukuth run "
        "kale na. Type karana thanata udin thiyena card eka "
        "balala Approve ✅ hari Reject ❌ hari obanna, nathnam "
        "'kali job %d allow karanna' / 'kali job %d epa' kiyanna."
        % (job["id"], job["tool"], job.get("target") or "",
           ALLOWED_TOOLS.get(job["tool"], ""), job["id"], job["id"]),
        "Created Kali job #%d: %s %s\n%s\nNothing has run yet. "
        "Review the card above the message box and tap Approve ✅ "
        "or Reject ❌, or say 'kali job %d allow karanna' / "
        "'kali job %d epa'."
        % (job["id"], job["tool"], job.get("target") or "",
           ALLOWED_TOOLS.get(job["tool"], ""), job["id"], job["id"]))


def status_text(lang=language.SINGLISH):
    """Agent online? + recent jobs with results, for chat."""
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    agent = agent_status()
    if agent["online"]:
        head = pick("Kali agent එක online ✅ (අන්තිමට දැක්කේ %s)"
                    % _fmt_stamp(agent["last_seen"], lang),
                    "Kali agent eka online ✅ (anthimata dakke %s)"
                    % _fmt_stamp(agent["last_seen"], lang),
                    "Kali agent is online ✅ (last seen %s)"
                    % _fmt_stamp(agent["last_seen"], lang))
    elif agent["last_seen"]:
        head = pick("Kali agent එක offline (අන්තිමට දැක්කේ %s). "
                    "Lankawe computer එක on කරලා agent එක run "
                    "කරන්න." % _fmt_stamp(agent["last_seen"], lang),
                    "Kali agent eka offline (anthimata dakke %s). "
                    "Lankawe computer eka on karala agent eka run "
                    "karanna." % _fmt_stamp(agent["last_seen"], lang),
                    "Kali agent is offline (last seen %s). Turn on "
                    "the Sri Lanka computer and run the agent."
                    % _fmt_stamp(agent["last_seen"], lang))
    else:
        head = pick("Kali agent එක තවම connect වෙලා නැහැ. "
                    "Lankawe computer එකේ kali_agent.py install "
                    "කරලා run කළාම මෙතන online කියලා පෙනෙයි.",
                    "Kali agent eka thama connect wela na. "
                    "Lankawe computer eke kali_agent.py install "
                    "karala run kalama methana online kiyala "
                    "penei.",
                    "The Kali agent has not connected yet. Once "
                    "kali_agent.py is installed and running on the "
                    "Sri Lanka computer it will show online here.")
    jobs = all_jobs()[-5:]
    if not jobs:
        return head + "\n" + pick(
            "තාම Kali job එකක් නැහැ. 'Kali eken google.com ping "
            "karanna' වගේ කියන්න, මම approval card එකක් හදන්නම්.",
            "Thama Kali job ekak na. 'Kali eken google.com ping "
            "karanna' wage kiyanna, mama approval card ekak "
            "hadannam.",
            "No Kali jobs yet. Ask e.g. 'ping google.com from "
            "Kali' and I'll make an approval card.")
    lines = [head, pick("අන්තිම Kali jobs:", "Anthima Kali jobs:",
                        "Recent Kali jobs:")]
    for job in jobs:
        lines.append("- #%d %s %s [%s] %s" % (
            job.get("id"), job.get("tool"), job.get("target") or "",
            job.get("status"), _fmt_stamp(job.get("created"), lang)))
        if job.get("status") in ("done", "failed") and \
                job.get("output"):
            lines.append(job["output"][:1500])
    return "\n".join(lines)
