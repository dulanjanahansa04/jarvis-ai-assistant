"""Self-update proposals - JARVIS proposes, Dulanjan approves.

Dulanjan's rule (2026-12-26): JARVIS may update its own code, but
only like a post upload - it must ask for his permission first and
he reviews before anything is applied. So a feature request never
changes code directly:

  1. Dulanjan asks for a feature/tool ("photo tool ekak add karanna")
  2. The API brain writes a PROPOSAL (title, Singlish explanation,
     risks, full new content for each file) - stored in permanent
     memory as *pending*. Nothing is applied.
  3. The web page shows a proposal card (summary + files + code)
     with Approve / Reject buttons; chat commands work too
     ("proposals balanna", "proposal 1 allow karanna",
     "proposal 1 epa").
  4. Only on Dulanjan's approval, and only if JARVIS_GITHUB_TOKEN
     is set in the environment (fine-grained token, ONLY the
     jarvis-ai-assistant repo, Contents read/write), the change is
     committed to GitHub main via the GitHub API and Render
     auto-deploys it. Without the token the proposal is marked
     approved-awaiting-token and nothing is pushed.
  5. The previous commit SHA is recorded with every applied
     proposal, so a bad change can be rolled back on GitHub.

Safety rails (checked when a proposal is created AND again when it
is approved, so stored data can never bypass them):
- Allowlisted paths only: core/*.py, web/*, tests/*.py, README.md.
  Never .env/secrets, data/, Dockerfile, render.yaml, requirements
  (deploy/dependency changes stay manual), and never this file
  itself - a proposal must not be able to remove the approval gate.
- Size caps: at most 8 files, 60k chars each, 150k total.
- Python files must compile (syntax check) or the proposal is
  rejected before Dulanjan even sees an Approve button.
- Content that looks like a real secret (token/key/password value)
  is rejected. The GitHub token itself lives only in the
  environment - never in code, memory, chat or logs.
"""

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

from core import language, memory

_ROOT = Path(__file__).resolve().parent.parent

MAX_FILES = 8
MAX_FILE_CHARS = 60000
MAX_TOTAL_CHARS = 150000
MAX_PROPOSALS_KEPT = 50
GITHUB_TIMEOUT = 20
DEFAULT_REPO = "dulanjanahansa04/jarvis-ai-assistant"

_ALLOWED_PREFIXES = ("core/", "web/", "tests/")
_ALLOWED_EXACT = {"README.md"}
# The approval gate itself is off-limits to proposals.
_FORBIDDEN_EXACT = {"core/proposals.py"}
_ALLOWED_EXTS = {".py", ".html", ".js", ".css", ".md", ".txt"}

_SECRET_PATTERNS = (
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"postgres(?:ql)?://[^\s'\"]+:[^\s'\"]+@"),
    re.compile(
        r"(JARVIS_TOKEN|JARVIS_API_KEY|JARVIS_GITHUB_TOKEN|"
        r"DATABASE_URL)\s*[:=]\s*['\"][^'\"]{8,}['\"]"),
)


class ProposalError(Exception):
    """Proposal invalid/failed; message is safe to show Dulanjan."""


# --- validation -----------------------------------------------------------

def _validate_path(path):
    path = str(path or "").strip().replace("\\", "/")
    if not path or path.startswith("/") or ".." in path.split("/"):
        raise ProposalError("File path eka hari na: %r" % path)
    if path in _FORBIDDEN_EXACT:
        raise ProposalError(
            "%s wenas karanna proposal walin ba (approval gate eka "
            "araksha karanna)." % path)
    if path not in _ALLOWED_EXACT and not path.startswith(
            _ALLOWED_PREFIXES):
        raise ProposalError(
            "Me file eka proposal ekakin wenas karanna ba: %s "
            "(core/, web/, tests/, README.md witharai puluwan)" % path)
    if Path(path).suffix.lower() not in _ALLOWED_EXTS:
        raise ProposalError("Me file type eka ba: %s" % path)
    return path


def _strip_code_fence(content):
    """Normalize brain file content into plain code.

    Live failures 2026-12-26 (core/wifi.py, syntax line 1) came
    from Gemini returning content as: markdown fences (with
    leading spaces/BOM, or no closing fence), prose before the
    code, or literal \\n escapes instead of real newlines
    (double-escaped JSON). Clean all of those here.
    """
    text = str(content).lstrip("\ufeff").replace("\r\n", "\n")
    # Double-escaped: literal \n/\t and (almost) no real newlines.
    if text.count("\n") < 3 and "\\n" in text:
        text = (text.replace("\\r\\n", "\n").replace("\\n", "\n")
                .replace("\\t", "\t").replace('\\"', '"'))
    lines = text.strip("\n").split("\n")
    # Drop leading blank/fence lines (```python, ```, ~~~py ...).
    while lines and (not lines[0].strip()
                     or lines[0].strip().startswith(("```", "~~~"))):
        lines.pop(0)
    while lines and (not lines[-1].strip()
                     or lines[-1].strip().startswith(("```", "~~~"))):
        lines.pop()
    return "\n".join(lines) + "\n"


_CODE_START = re.compile(
    r"^\s*(#|import\s|from\s|def\s|class\s|@|\"\"\"|\'\'\')")


def _repair_python(content):
    """Last-resort repair before the syntax check.

    Drop any remaining fence lines, then leading prose lines
    before the first real code line (import/def/class/#...).
    Returns content that compiles, or the original if no
    repair works (the caller then raises the syntax error).
    """
    try:
        compile(content, "<proposal>", "exec")
        return content
    except SyntaxError:
        pass
    lines = [ln for ln in content.split("\n")
             if not ln.strip().startswith(("```", "~~~"))]
    starts = [i for i, ln in enumerate(lines)
              if _CODE_START.match(ln)] or [0]
    for i in starts:
        # Also drop trailing prose lines after the code.
        for j in range(len(lines), i, -1):
            candidate = "\n".join(lines[i:j]).strip("\n") + "\n"
            try:
                compile(candidate, "<proposal>", "exec")
                return candidate
            except SyntaxError:
                continue
    return content


def validate_files(files):
    """Clean + check proposal files. Returns [{path, content}]."""
    if not isinstance(files, list) or not files:
        raise ProposalError("Proposal eke files mukuth na.")
    if len(files) > MAX_FILES:
        raise ProposalError(
            "Files godak wadiyi (max %d). Podi wenasak widihata "
            "ayeth illanna." % MAX_FILES)
    cleaned, seen, total = [], set(), 0
    for item in files:
        if not isinstance(item, dict):
            raise ProposalError("Proposal file ekak kiyawanna bari una.")
        path = _validate_path(item.get("path"))
        content = item.get("content")
        if isinstance(content, str):
            content = _strip_code_fence(content)
        if not isinstance(content, str) or not content.strip():
            raise ProposalError("%s eke content eka na." % path)
        if path in seen:
            raise ProposalError("%s deparak thiyenawa." % path)
        seen.add(path)
        if len(content) > MAX_FILE_CHARS:
            raise ProposalError("%s godak lokui." % path)
        total += len(content)
        if total > MAX_TOTAL_CHARS:
            raise ProposalError("Proposal eka sampurnayenma godak lokui.")
        for pattern in _SECRET_PATTERNS:
            if pattern.search(content):
                raise ProposalError(
                    "%s eke secret ekak wage deyak thiyenawa. "
                    "Secrets code eke danna ba, environment eke "
                    "witharai." % path)
        if path.endswith(".py"):
            content = _repair_python(content)
            try:
                compile(content, path, "exec")
            except SyntaxError as exc:
                raise ProposalError(
                    "%s eke Python syntax waradi (line %s). "
                    "Proposal eka reject kala, mukuth apply une na."
                    % (path, exc.lineno or "?"))
        cleaned.append({"path": path, "content": content})
    return cleaned


# --- storage (permanent memory, survives restarts/brain swaps) ------------

def _stamp():
    try:
        from core import clock
        return clock.now().isoformat(timespec="seconds")
    except Exception:  # noqa: BLE001
        from datetime import datetime
        return datetime.now().isoformat(timespec="seconds")


def _norm_key(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text or "").lower()).strip()


def create_proposal(title, explanation, files, risks="", request=""):
    """Validate and store a pending proposal. Returns the proposal.

    Duplicate guard (2027-01-02: Gmail #7 and #8, same feature):
    asking again / a brain retry while the same proposal is still
    undecided returns the existing one instead of stacking a
    second pending copy Dulanjan then has to approve twice."""
    cleaned = validate_files(files)
    title = str(title or "Aluth feature ekak").strip()[:200]
    request = str(request or "").strip()[:500]

    def _create(data):
        proposals = data.setdefault("proposals", [])
        for old in proposals:
            if not isinstance(old, dict) or \
                    old.get("status") != "pending":
                continue
            old_words = set(_norm_key(old.get("title")).split())
            new_words = set(_norm_key(title).split())
            similar = len(old_words & new_words) >= 4 and \
                len(old_words & new_words) / max(
                    len(old_words | new_words), 1) >= 0.75
            if _norm_key(old.get("title")) == _norm_key(title) \
                    or similar:
                return dict(old)
        new_id = max([p.get("id", 0) for p in proposals
                      if isinstance(p, dict)] + [0]) + 1
        proposal = {
            "id": new_id,
            "title": title,
            "explanation": str(explanation or "").strip()[:2000],
            "risks": str(risks or "").strip()[:1000],
            "request": request,
            "files": cleaned,
            "status": "pending",
            "created": _stamp(),
            "decided": "",
            "commit_sha": "",
            "previous_sha": "",
            "note": "",
        }
        proposals.append(proposal)
        # Keep history bounded; never drop a still-pending proposal.
        while len(proposals) > MAX_PROPOSALS_KEPT:
            for i, old in enumerate(proposals):
                if old.get("status") != "pending":
                    proposals.pop(i)
                    break
            else:
                break
        return dict(proposal)

    stored, saved = memory.mutate(_create)
    if not saved or get_proposal(stored["id"]) is None:
        raise ProposalError(
            "Proposal eka save une na. Ayeth try karanna.")
    return get_proposal(stored["id"])


def all_proposals():
    return [dict(p) for p in memory._load().get("proposals", [])
            if isinstance(p, dict)]


def get_proposal(proposal_id):
    items = all_proposals()
    for proposal in items:
        if proposal.get("id") == proposal_id:
            return proposal
    # Legacy/offset ids: Dulanjan approves by the number he was
    # shown. If no exact id, map small numbers by pending order,
    # then by stored order, so a shown #2 can still be approved.
    try:
        number = int(proposal_id)
    except (TypeError, ValueError):
        return None
    pending = [p for p in items if p.get("status") in
               ("pending", "approved_awaiting_token", "apply_failed")]
    if 1 <= number <= len(pending):
        return pending[number - 1]
    if 1 <= number <= len(items):
        return items[number - 1]
    return None


def pending_proposals():
    return [p for p in all_proposals() if p.get("status") == "pending"]


def _update(proposal_id, **changes):
    """Atomically update one proposal; None if missing/unsaved.

    Returning None on a failed permanent save matters: approve
    must never tell Dulanjan "applied" when the decision was not
    stored and would revert to pending after a restart."""
    def _apply(data):
        for proposal in data.get("proposals", []):
            if isinstance(proposal, dict) and \
                    proposal.get("id") == proposal_id:
                proposal.update(changes)
                return dict(proposal)
        return None

    updated, saved = memory.mutate(_apply)
    if updated is None or not saved:
        return None
    # Verify the stored copy really carries the new status.
    stored = get_proposal(proposal_id)
    if stored is None or ("status" in changes and
                          stored.get("status") != changes["status"]):
        return None
    return stored


def public_view(proposal):
    """What the web card / API shows (code included for review)."""
    return {
        "id": proposal.get("id"),
        "title": proposal.get("title", ""),
        "explanation": proposal.get("explanation", ""),
        "risks": proposal.get("risks", ""),
        "request": proposal.get("request", ""),
        "status": proposal.get("status", ""),
        "created": proposal.get("created", ""),
        "decided": proposal.get("decided", ""),
        "commit_sha": proposal.get("commit_sha", ""),
        "previous_sha": proposal.get("previous_sha", ""),
        "note": proposal.get("note", ""),
        "files": [{"path": f.get("path", ""),
                   "chars": len(f.get("content", "")),
                   "content": f.get("content", "")}
                  for f in proposal.get("files", [])],
    }


# --- GitHub apply (only after Dulanjan approves) --------------------------

def github_token():
    return os.environ.get("JARVIS_GITHUB_TOKEN", "").strip()


def github_repo():
    return (os.environ.get("JARVIS_GITHUB_REPO", "").strip()
            or DEFAULT_REPO)


def _github(method, path, token, payload=None):
    request = urllib.request.Request(
        "https://api.github.com" + path,
        data=(json.dumps(payload).encode("utf-8")
              if payload is not None else None),
        method=method,
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "jarvis-self-update",
        })
    try:
        with urllib.request.urlopen(
                request, timeout=GITHUB_TIMEOUT) as response:
            return json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        # Never include the token or response secrets in the message.
        raise ProposalError(
            "GitHub eken error ekak awa (HTTP %d). Token eka hari "
            "repo ekata Contents write permission thiyenawada "
            "balanna." % exc.code)
    except (urllib.error.URLError, OSError, ValueError):
        raise ProposalError(
            "GitHub ekata connect wenna bari una. Ayeth try karanna.")


def _apply_to_github(proposal):
    """Commit proposal files to main. Returns (commit, previous)."""
    token = github_token()
    repo = github_repo()
    base = "/repos/%s" % repo
    ref = _github("GET", base + "/git/ref/heads/main", token)
    previous_sha = ref["object"]["sha"]
    commit = _github("GET", base + "/git/commits/" + previous_sha,
                     token)
    tree_items = []
    for item in proposal["files"]:
        blob = _github("POST", base + "/git/blobs", token,
                       {"content": item["content"],
                        "encoding": "utf-8"})
        tree_items.append({"path": item["path"], "mode": "100644",
                           "type": "blob", "sha": blob["sha"]})
    tree = _github("POST", base + "/git/trees", token,
                   {"base_tree": commit["tree"]["sha"],
                    "tree": tree_items})
    new_commit = _github("POST", base + "/git/commits", token, {
        "message": "JARVIS proposal #%d: %s\n\nApproved by Dulanjan "
                   "in JARVIS before applying."
                   % (proposal["id"], proposal["title"]),
        "tree": tree["sha"],
        "parents": [previous_sha],
    })
    _github("PATCH", base + "/git/refs/heads/main", token,
            {"sha": new_commit["sha"]})
    return new_commit["sha"], previous_sha


def approve_proposal(proposal_id, lang=language.SINGLISH):
    """Dulanjan tapped Approve. Returns a reply in his language."""
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    proposal = get_proposal(proposal_id)
    if proposal is None:
        return pick("ඒ අංකයේ proposal එකක් නැහැ.",
                    "E ankaye proposal ekak na.",
                    "There is no proposal with that number.")
    proposal_id = proposal.get("id", proposal_id)
    if proposal.get("status") not in ("pending",
                                      "approved_awaiting_token",
                                      "apply_failed"):
        return pick(
            "Proposal #%d දැනටමත් %s." % (proposal_id,
                                          proposal.get("status")),
            "Proposal #%d danatamath %s." % (proposal_id,
                                            proposal.get("status")),
            "Proposal #%d is already %s." % (proposal_id,
                                             proposal.get("status")))
    try:
        # Re-validate stored files: approval never bypasses the rails.
        proposal["files"] = validate_files(proposal.get("files"))
    except ProposalError as exc:
        _update(proposal_id, status="rejected", decided=_stamp(),
                note=str(exc))
        return pick(
            "Proposal එක ආරක්ෂා check එකෙන් fail වුණා, apply කළේ "
            "නැහැ: %s" % exc,
            "Proposal eka araksha check eken fail una, apply kale "
            "na: %s" % exc,
            "The proposal failed its safety check and was not "
            "applied: %s" % exc)
    if not github_token():
        if _update(proposal_id, status="approved_awaiting_token",
                   decided=_stamp(),
                   note="JARVIS_GITHUB_TOKEN set karala na.") is None:
            return pick(
                "Proposal #%d approve eka save une na, ayeth "
                "'proposal %d allow karanna' kiyanna."
                % (proposal_id, proposal_id),
                "Proposal #%d approve eka save une na, ayeth "
                "'proposal %d allow karanna' kiyanna."
                % (proposal_id, proposal_id),
                "Approving proposal #%d was not saved; say "
                "'proposal %d allow karanna' again."
                % (proposal_id, proposal_id))
        return pick(
            "හරි, proposal #%d approve කළා ✅ ඒත් GitHub token එක "
            "තවම set කරලා නැති නිසා code එක තවම apply වුණේ "
            "නැහැ. Render Environment එකට JARVIS_GITHUB_TOKEN "
            "දාලා, ආයෙත් 'proposal %d allow karanna' කියන්න."
            % (proposal_id, proposal_id),
            "Hari, proposal #%d approve kala ✅ Eth GitHub token "
            "eka thama set karala nathi nisa code eka thama apply "
            "une na. Render Environment ekata JARVIS_GITHUB_TOKEN "
            "dala, ayeth 'proposal %d allow karanna' kiyanna."
            % (proposal_id, proposal_id),
            "Approved proposal #%d ✅ but no GitHub token is set "
            "yet, so nothing was applied. Set JARVIS_GITHUB_TOKEN "
            "in the Render Environment, then say 'proposal %d "
            "allow karanna' again." % (proposal_id, proposal_id))
    try:
        commit_sha, previous_sha = _apply_to_github(proposal)
    except ProposalError as exc:
        _update(proposal_id, status="apply_failed", note=str(exc))
        return pick(
            "Proposal #%d apply කරන්න බැරි වුණා: %s ආයෙත් "
            "'proposal %d allow karanna' කියලා try කරන්න පුළුවන්."
            % (proposal_id, exc, proposal_id),
            "Proposal #%d apply karanna bari una: %s Ayeth "
            "'proposal %d allow karanna' kiyala try karanna "
            "puluwan." % (proposal_id, exc, proposal_id),
            "Could not apply proposal #%d: %s You can retry with "
            "'proposal %d allow karanna'."
            % (proposal_id, exc, proposal_id))
    if _update(proposal_id, status="applied", decided=_stamp(),
               commit_sha=commit_sha, previous_sha=previous_sha,
               note="") is None:
        return pick(
            "Proposal #%d GitHub commit %s apply una, eth status "
            "eka save une na. Ayeth allow karanna epa, mata "
            "kiyanna." % (proposal_id, commit_sha[:7]),
            "Proposal #%d GitHub commit %s apply una, eth status "
            "eka save une na. Ayeth allow karanna epa, mata "
            "kiyanna." % (proposal_id, commit_sha[:7]),
            "Proposal #%d was committed (%s) but its status was "
            "not saved. Do not approve again; tell me."
            % (proposal_id, commit_sha[:7]))
    return pick(
        "Proposal #%d apply කළා ✅ GitHub commit %s. Render එක "
        "auto deploy වෙනවා, විනාඩි කිහිපයකින් අලුත් feature එක "
        "වැඩ කරයි. අවුලක් වුණොත් කලින් commit එක %s වලට "
        "rollback කරන්න පුළුවන්."
        % (proposal_id, commit_sha[:7], previous_sha[:7]),
        "Proposal #%d apply kala ✅ GitHub commit %s. Render eka "
        "auto deploy wenawa, vinadi kihipayakin aluth feature eka "
        "wada karai. Awulak unoth kalin commit eka %s walata "
        "rollback karanna puluwan."
        % (proposal_id, commit_sha[:7], previous_sha[:7]),
        "Proposal #%d applied ✅ GitHub commit %s. Render will "
        "auto-deploy; the new feature works in a few minutes. "
        "Previous commit %s is the rollback point."
        % (proposal_id, commit_sha[:7], previous_sha[:7]))


def reject_proposal(proposal_id, lang=language.SINGLISH):
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    proposal = get_proposal(proposal_id)
    if proposal is None:
        return pick("ඒ අංකයේ proposal එකක් නැහැ.",
                    "E ankaye proposal ekak na.",
                    "There is no proposal with that number.")
    proposal_id = proposal.get("id", proposal_id)
    if proposal.get("status") == "applied":
        return pick("Proposal #%d දැනටමත් apply වෙලා." % proposal_id,
                    "Proposal #%d danatamath apply wela." % proposal_id,
                    "Proposal #%d is already applied." % proposal_id)
    if _update(proposal_id, status="rejected",
               decided=_stamp()) is None:
        return pick(
            "Proposal #%d reject eka save une na, ayeth try "
            "karanna." % proposal_id,
            "Proposal #%d reject eka save une na, ayeth try "
            "karanna." % proposal_id,
            "Rejecting proposal #%d was not saved; try again."
            % proposal_id)
    return pick(
        "හරි, proposal #%d reject කළා. Code එකට මුකුත් වුණේ නැහැ."
        % proposal_id,
        "Hari, proposal #%d reject kala. Code ekata mukuth une na."
        % proposal_id,
        "Done, proposal #%d rejected. No code was changed."
        % proposal_id)


# --- generating a proposal with the API brain -----------------------------

# Proposal context, trimmed 2026-12-26 for reply delay: the old
# 60k budget included web/index.html (35k) for every request and
# actually SKIPPED core/commands.py (52k > remaining budget), so
# the brain wired features blind. Now: engine + a commands excerpt
# (routing tail, where new commands hook in) always; web/language/
# brain only when the request is about those. Prefer a NEW small
# module + tiny wiring over replacing a huge file.
_CONTEXT_BUDGET = 24000
_WEB_WORDS = ("photo", "image", "web", "page", "button", "ui",
              "screen", "lock", "voice", "mic", "camera", "face",
              "upload", "display", "penwanna")
_BRAIN_WORDS = ("chat", "katha", "reply", "uththara", "brain",
                "language", "sinhala", "singlish")


def _commands_excerpt(content):
    """Routing-relevant slice of commands.py (imports + handle tail)."""
    head = content[:1200]
    marker = "    # --- feature/tool request"
    idx = content.find(marker)
    tail = content[idx:] if idx >= 0 else content[-6000:]
    return (head + "\n# ... [middle commands omitted for speed; "
            "do NOT replace this whole file, add a new module and "
            "wire it in the routing section below] ...\n" + tail)


def _codebase_context(request=""):
    """File tree + only the code relevant to this request."""
    tree = []
    for folder in ("core", "core/models", "web", "tests"):
        base = _ROOT / folder
        if base.is_dir():
            for path in sorted(base.iterdir()):
                if path.is_file() and path.suffix in _ALLOWED_EXTS:
                    tree.append("%s/%s" % (folder, path.name))
    parts = ["Files in the repo:\n" + "\n".join(tree + ["README.md"])]
    lowered = (request or "").lower()
    wanted = ["core/engine.py"]
    if any(w in lowered for w in _WEB_WORDS):
        wanted.append("web/index.html")
    if any(w in lowered for w in _BRAIN_WORDS):
        wanted += ["core/language.py", "core/brain.py"]
    budget = _CONTEXT_BUDGET
    for rel in wanted:
        try:
            content = (_ROOT / rel).read_text(encoding="utf-8")
        except OSError:
            continue
        if rel == "web/index.html" and len(content) > 14000:
            content = content[:14000] + "\n<!-- truncated -->"
        if len(content) > budget:
            continue
        budget -= len(content)
        parts.append("=== %s (current content) ===\n%s"
                     % (rel, content))
    try:
        commands = (_ROOT / "core/commands.py").read_text(
            encoding="utf-8")
        excerpt = _commands_excerpt(commands)
        if len(excerpt) <= budget:
            parts.append("=== core/commands.py (excerpt) ===\n%s"
                         % excerpt)
    except OSError:
        pass
    return "\n\n".join(parts)


def _generation_messages(request, lang):
    lang_name = {language.SINHALA: "Sinhala script",
                 language.SINGLISH: "Singlish (Sinhala in Roman "
                                    "letters)",
                 language.ENGLISH: "English"}.get(lang, "Singlish")
    system = (
        "You are JARVIS's code-proposal writer. Dulanjan asked for a "
        "new feature. You must NOT claim anything is applied: you "
        "only write a proposal that Dulanjan will review and approve "
        "or reject before any code changes.\n"
        "Reply with ONLY one JSON object, no markdown fences:\n"
        '{"title": "short title", "explanation": "what it does and '
        'how Dulanjan will use it, in ' + lang_name + '", '
        '"risks": "honest risks/limits, in ' + lang_name + '", '
        '"files": [{"path": "core/example.py", "content": "FULL '
        'new file content"}]}\n'
        "Rules: at most 4 files; paths only under core/ (new module "
        "preferred, e.g. core/photo.py), web/, tests/, or README.md; "
        "NEVER core/proposals.py, server.py, Dockerfile, "
        "requirements, .env or data files; no new dependencies "
        "(Python 3.8 standard library only); no secrets or API keys "
        "in code (environment variables only); when replacing an "
        "existing file, include its COMPLETE content with your "
        "change merged in, keeping all existing behaviour; wire the "
        "feature into core/commands.py routing if it needs a chat "
        "command; new .py files MUST start with a # comment or an "
        "import line and contain plain Python only - no prose, "
        "no markdown fences, no literal \\n escapes; keep it "
        "small and safe; add a test in "
        "tests/test_jarvis.py only if you can include that whole "
        "file correctly, otherwise skip tests.")
    user = ("Dulanjan's request: %s\n\nCurrent codebase:\n%s"
            % (request, _codebase_context(request)))
    return [{"role": "system", "content": system},
            {"role": "user", "content": user}]


def _remove_trailing_commas(text):
    """Drop commas directly before } or ] (outside strings)."""
    out, in_string, escaped = [], False, False
    for i, char in enumerate(text):
        if in_string:
            out.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
            out.append(char)
        elif char == ",":
            rest = text[i + 1:].lstrip()
            if rest[:1] in ("}", "]"):
                continue  # trailing comma: skip it
            out.append(char)
        else:
            out.append(char)
    return "".join(out)


def _parse_proposal_json(raw):
    """Extract the proposal object from a brain reply, robustly.

    Live replies arrive fenced (```json ... ```), wrapped in
    prose ("Here is the proposal: {...} Hope this helps"), or
    with trailing commas - all of which used to fail with
    "kiyawanna bari una" (2026-12-26). Scan every "{" with the
    JSON decoder (strict=False tolerates raw newlines inside
    file-content strings) and take the first object that looks
    like a proposal.
    """
    text = (raw or "").strip()
    if not text:
        raise ProposalError(
            "Brain eken proposal eka hariyata awe na. Ayeth "
            "ketiyen illala balanna.")
    decoder = json.JSONDecoder(strict=False)
    candidates = [text, _remove_trailing_commas(text)]
    # Fenced blocks first: the JSON is usually inside one.
    for block in re.findall(r"```(?:json)?\s*\n?(.*?)```",
                            text, re.DOTALL):
        candidates.insert(0, block)
        candidates.insert(1, _remove_trailing_commas(block))
    fallback = None
    for candidate in candidates:
        for match in re.finditer(r"\{", candidate):
            try:
                data, _ = decoder.raw_decode(
                    candidate[match.start():])
            except ValueError:
                continue
            if not isinstance(data, dict):
                continue
            if "files" in data or "title" in data:
                return data
            if fallback is None:
                fallback = data
    if fallback is not None:
        return fallback
    raise ProposalError(
        "Brain eken apu proposal eka kiyawanna bari una. "
        "Ayeth try karanna.")


def generate_proposal(request, lang=language.SINGLISH):
    """Ask the API brain for a proposal and store it pending.

    Raises ProposalError with a Singlish message on any failure.
    Nothing is applied here - ever. Dulanjan approves separately.
    """
    from core import model
    if not model.api_configured():
        raise ProposalError(
            "Proposal hadanna API brain eka on wenna one "
            "(JARVIS_MODEL=api + JARVIS_API_KEY). Danata eka na, "
            "e nisa mata code proposal hadanna ba.")
    adapter = model.get_model()
    from core.models.base import ModelUnavailable
    messages = _generation_messages(request, lang)
    # One automatic retry: a malformed reply (unparseable JSON,
    # fenced code, Python syntax error) goes back to the brain
    # with the exact error, instead of failing Dulanjan's
    # request outright (live bugs 2026-12-26).
    for attempt in (1, 2, 3):  # up to 2 retries
        try:
            raw = adapter.generate_raw(
                messages, max_tokens=4000, lang=lang)
        except ModelUnavailable as exc:
            raise ProposalError(str(exc))
        except Exception:  # noqa: BLE001 - never crash here
            raise ProposalError(
                "Proposal eka hadaddi prashnayak una. Ayeth "
                "try karanna.")
        try:
            data = _parse_proposal_json(raw)
            # Validate before storing so syntax/path/secret
            # failures also get the retry.
            validate_files(data.get("files"))
        except ProposalError as exc:
            if attempt == 3:
                raise
            messages = messages + [
                {"role": "assistant",
                 "content": (raw or "")[:12000]},
                {"role": "user", "content":
                 "That proposal FAILED validation with this "
                 "exact error: %s\n"
                 "Return the corrected COMPLETE proposal now. "
                 "STRICT FORMAT: reply with ONLY one JSON "
                 "object - no prose before or after, no markdown "
                 "fences anywhere (not around the JSON and not "
                 "inside file content; file content is raw code "
                 "only), no trailing commas, all JSON strings "
                 "properly escaped, and every .py file must be "
                 "valid Python 3.8 syntax. Same schema: "
                 '{"title": ..., "explanation": ..., '
                 '"risks": ..., "files": [{"path": ..., '
                 '"content": ...}]}' % exc},
            ]
            continue
        return create_proposal(
            data.get("title"), data.get("explanation"),
            data.get("files"), risks=data.get("risks"),
            request=request)


def summary_text(proposal, lang=language.SINGLISH):
    """Chat summary when a proposal is created or viewed.

    Status-aware: an applied/rejected proposal must never be
    re-announced as newly created with an approve instruction
    (interface test: viewing applied proposal #2 told Dulanjan
    to approve it again). Only pending asks for approval.
    """
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    files = ", ".join(f.get("path", "")
                      for f in proposal.get("files", []))
    status = proposal.get("status", "pending")
    created = status == "pending"
    head = pick(
        ("Proposal #%d haduwa [%s]: %s\n%s\nFiles: %s\nRisks: %s"
         if created else
         "Proposal #%d [%s]: %s\n%s\nFiles: %s\nRisks: %s")
        % (proposal["id"], status, proposal["title"],
           proposal["explanation"], files,
           proposal.get("risks") or "-"),
        "Proposal #%d [%s]: %s\n%s\nFiles: %s\nRisks: %s"
        % (proposal["id"], status, proposal["title"],
           proposal["explanation"], files,
           proposal.get("risks") or "-"),
        "Proposal #%d [%s]: %s\n%s\nFiles: %s\nRisks: %s"
        % (proposal["id"], status, proposal["title"],
           proposal["explanation"], files,
           proposal.get("risks") or "-"))
    if created and lang == language.SINGLISH:
        head = head.replace("Proposal #%d [pending]:" % proposal["id"],
                            "Proposal #%d haduwa [pending]:"
                            % proposal["id"], 1)
    if created and lang == language.ENGLISH:
        head = head.replace("Proposal #%d [pending]:" % proposal["id"],
                            "Created proposal #%d [pending]:"
                            % proposal["id"], 1)
    if status == "applied":
        commit = (proposal.get("commit_sha") or "")[:7]
        return head + pick(
            "\nමේක දැනටමත් apply වෙලා ඉවරයි%s. ආයෙත් මුකුත් "
            "කරන්න ඕනේ නැහැ."
            % ((" (GitHub commit %s)" % commit) if commit else ""),
            "\nMeka danatamath apply wela iwarai%s. Ayeth mukuth "
            "karanna one na."
            % ((" (GitHub commit %s)" % commit) if commit else ""),
            "\nAlready applied%s. Nothing more to do."
            % ((" (GitHub commit %s)" % commit) if commit else ""))
    if status == "rejected":
        return head + pick(
            "\nමේක reject කරලා. Code එකට මුකුත් වුණේ නැහැ.",
            "\nMeka reject karala. Code ekata mukuth une na.",
            "\nThis was rejected. No code was changed.")
    if status == "approved_awaiting_token":
        return head + pick(
            "\nApprove කරලා, ඒත් GitHub token එක නැති නිසා තාම "
            "apply වුණේ නැහැ.",
            "\nApprove karala, eth GitHub token eka nathi nisa "
            "thama apply une na.",
            "\nApproved, but not applied yet - no GitHub token.")
    if status == "apply_failed":
        return head + pick(
            "\nApply කරන්න බැරි වුණා. ආයෙත් 'proposal %d allow "
            "karanna' කියලා try කරන්න පුළුවන්." % proposal["id"],
            "\nApply karanna bari una. Ayeth 'proposal %d allow "
            "karanna' kiyala try karanna puluwan." % proposal["id"],
            "\nApplying failed. Retry with 'proposal %d allow "
            "karanna'." % proposal["id"])
    return head + pick(
        "\nමම තාම මුකුත් apply කළේ නැහැ. Type කරන තැනට උඩින් "
        "තියෙන කොළ පාට card එක බලලා Approve ✅ හරි Reject ❌ "
        "හරි ඔබන්න, නැත්නම් 'proposal %d allow karanna' / "
        "'proposal %d epa' කියන්න."
        % (proposal["id"], proposal["id"]),
        "\nMama thama mukuth apply kale na. Type karana thanata "
        "udin thiyena kola paata card eka balala Approve ✅ hari "
        "Reject ❌ hari obanna, nathnam 'proposal %d allow "
        "karanna' / 'proposal %d epa' kiyanna."
        % (proposal["id"], proposal["id"]),
        "\nNothing is applied yet. Review the green card "
        "directly above the message box and tap Approve ✅ or "
        "Reject ❌, or say 'proposal %d allow karanna' / "
        "'proposal %d epa'." % (proposal["id"], proposal["id"]))
