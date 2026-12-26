"""Stage 3 approval actions - JARVIS drafts, Dulanjan approves.

Dulanjan approved Stage 3 on 2026-12-26: post ekak danna,
message ekak yawanna wage dewal JARVIS mulinma oyata pennala,
oya approve karata passe witharai.

Honest boundary: JARVIS has NO Facebook/email/message
credentials and cannot publish or send anything itself. So an
approved action becomes "approved_ready": copy-ready content
Dulanjan can copy/download and post himself, or give to Rocky
to post/send with his approval. JARVIS must NEVER claim
anything was published or sent.

Flow (same gate as proposals/Kali jobs):
  1. Brain calls draft_action(kind, title, content, target) -
     only stores PENDING and shows an approval card.
  2. Dulanjan approves card / "action N allow karanna" ->
     approved_ready with copy + download. Nothing published.
  3. Reject -> rejected, nothing happens.

Actions live in permanent memory (Postgres/file), surviving
restarts and brain swaps.
"""

import re
from datetime import datetime, timezone

from core import language, memory

MAX_ACTIONS_KEPT = 50
MAX_TITLE_LEN = 120
MAX_CONTENT_LEN = 10000
MAX_TARGET_LEN = 200

KINDS = {
    "facebook_post": "Facebook post ekak",
    "message": "Message ekak",
    "email": "Email ekak",
}

_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class ActionError(Exception):
    """Invalid action; message is safe to show Dulanjan."""


def _stamp():
    try:
        from core import clock
        return clock.now().isoformat(timespec="seconds")
    except Exception:  # noqa: BLE001
        return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _clean(value, cap):
    text = _CONTROL_RE.sub("", str(value or ""))
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()[:cap]


def _actions(data):
    return data.setdefault("actions", [])


def create_action(kind, title, content, target=""):
    """Store a PENDING draft. Nothing is published or sent."""
    kind = str(kind or "").strip().lower()
    if kind not in KINDS:
        raise ActionError(
            "'%s' kiyana action kind eka na. Puluwan ewa: %s."
            % (kind, ", ".join(sorted(KINDS))))
    title = _clean(title, MAX_TITLE_LEN).replace("\n", " ")
    content = _clean(content, MAX_CONTENT_LEN)
    target = _clean(target, MAX_TARGET_LEN).replace("\n", " ")
    if not title:
        raise ActionError("Action ekata title ekak one.")
    if not content:
        raise ActionError("Action eke content ekak na.")
    data = memory._load()
    items = _actions(data)
    new_id = max([a.get("id", 0) for a in items
                  if isinstance(a, dict)] + [0]) + 1
    stamp = _stamp()
    action = {"id": new_id, "kind": kind, "title": title,
              "content": content, "target": target,
              "status": "pending_approval",
              "created": stamp, "decided": ""}
    items.append(action)
    while len(items) > MAX_ACTIONS_KEPT:
        for i, old in enumerate(items):
            if old.get("status") not in ("pending_approval",
                                          "approved_ready"):
                items.pop(i)
                break
        else:
            break
    memory._save(data)
    stored = get_action(new_id)
    if stored is None:
        raise ActionError("Action eka save une na. Ayeth try karanna.")
    return stored


def all_actions():
    return [dict(a) for a in memory._load().get("actions", [])
            if isinstance(a, dict)]


def get_action(action_id):
    for action in all_actions():
        if action.get("id") == action_id:
            return action
    return None


def _update(action_id, **changes):
    data = memory._load()
    for action in _actions(data):
        if isinstance(action, dict) and action.get("id") == action_id:
            action.update(changes)
            memory._save(data)
            return dict(action)
    return None


def public_view(action, with_content=False):
    view = {key: action.get(key) for key in (
        "id", "kind", "title", "target", "status",
        "created", "decided")}
    view["chars"] = len(action.get("content", ""))
    # Explicit honesty flags for brain/UI: never published.
    view["published"] = False
    view["sent"] = False
    if with_content:
        view["content"] = action.get("content", "")
    return view


def filename(action, ext="txt"):
    ext = "md" if str(ext).lower() == "md" else "txt"
    base = re.sub(r"[^A-Za-z0-9 _-]+", "", action.get("title", ""))
    base = re.sub(r"\s+", "-", base.strip()).strip("-_")[:60]
    return "%s.%s" % (base or "jarvis-action-%s" % action.get("id"),
                      ext)


def copy_text(action):
    """Copy-ready text: title/target header + content."""
    lines = []
    if action.get("kind") == "email":
        lines.append("Subject: %s" % action.get("title", ""))
        if action.get("target"):
            lines.append("To: %s" % action["target"])
        lines.append("")
    elif action.get("target"):
        lines.append("[%s -> %s]" % (KINDS.get(action.get("kind"), ""),
                                     action["target"]))
        lines.append("")
    lines.append(action.get("content", ""))
    return "\n".join(lines)


def _kind_label(action, lang):
    return KINDS.get(action.get("kind"), action.get("kind", ""))


def summary_text(action, lang=language.SINGLISH):
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    target = (" -> %s" % action["target"]) if action.get("target") else ""
    return pick(
        "Action #%d හැදුවා (%s%s): %s\n\n%s\n\nමම තාම මුකුත් "
        "publish/send කළේ නැහැ. Card එක බලලා Approve ✅ හරි "
        "Reject ❌ හරි ඔබන්න, නැත්නම් 'action %d allow karanna' "
        "/ 'action %d epa' කියන්න."
        % (action["id"], _kind_label(action, lang), target,
           action["title"], action["content"],
           action["id"], action["id"]),
        "Action #%d haduwa (%s%s): %s\n\n%s\n\nMama thama mukuth "
        "publish/send kale na. Card eka balala Approve ✅ hari "
        "Reject ❌ hari obanna, nathnam 'action %d allow karanna' "
        "/ 'action %d epa' kiyanna."
        % (action["id"], _kind_label(action, lang), target,
           action["title"], action["content"],
           action["id"], action["id"]),
        "Drafted action #%d (%s%s): %s\n\n%s\n\nNothing has "
        "been published or sent. Review the card and tap "
        "Approve ✅ or Reject ❌, or say 'action %d allow "
        "karanna' / 'action %d epa'."
        % (action["id"], _kind_label(action, lang), target,
           action["title"], action["content"],
           action["id"], action["id"]))


def approve_action(action_id, lang=language.SINGLISH):
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    action = get_action(action_id)
    if action is None:
        return pick("ඒ අංකයේ action එකක් නැහැ.",
                    "E ankaye action ekak na.",
                    "There is no action with that number.")
    if action.get("status") == "approved_ready":
        return _ready_text(action, lang, already=True)
    if action.get("status") != "pending_approval":
        return pick("Action #%d දැනටමත් %s."
                    % (action_id, action.get("status")),
                    "Action #%d danatamath %s."
                    % (action_id, action.get("status")),
                    "Action #%d is already %s."
                    % (action_id, action.get("status")))
    updated = _update(action_id, status="approved_ready",
                      decided=_stamp())
    return _ready_text(updated or action, lang)


def _ready_text(action, lang, already=False):
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    head = pick(
        "Action #%d දැනටමත් approve කරලා ready ✅"
        if already else
        "හරි, action #%d approve කළා ✅ Ready.",
        "Action #%d danatamath approve karala ready ✅"
        if already else
        "Hari, action #%d approve kala ✅ Ready.",
        "Action #%d is already approved and ready ✅"
        if already else
        "Approved action #%d ✅ It is ready."
    ) % action["id"]
    return head + "\n\n" + copy_text(action) + "\n\n" + pick(
        "මම මේක publish/send කළේ නැහැ — JARVIS ට Facebook/"
        "email login නැහැ. Card එකෙන් copy/download කරලා ඔබම "
        "post/send කරන්න, නැත්නම් Rocky ට දෙන්න, එයා ඔබේ "
        "approval එකෙන් post/send කරයි.",
        "Mama meka publish/send kale na - JARVIS ta Facebook/"
        "email login na. Card eken copy/download karala oyama "
        "post/send karanna, nathnam Rocky ta denna, eya oyage "
        "approval eken post/send karai.",
        "I did NOT publish/send this - JARVIS has no Facebook/"
        "email login. Copy/download it from the card and post/"
        "send it yourself, or give it to Rocky to post/send "
        "with your approval.")


def reject_action(action_id, lang=language.SINGLISH):
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    action = get_action(action_id)
    if action is None:
        return pick("ඒ අංකයේ action එකක් නැහැ.",
                    "E ankaye action ekak na.",
                    "There is no action with that number.")
    if action.get("status") == "approved_ready":
        return pick(
            "Action #%d දැනටමත් approve කරලා ready. Reject කරන්න "
            "බැහැ දැන්." % action_id,
            "Action #%d danatamath approve karala ready. Reject "
            "karanna ba dan." % action_id,
            "Action #%d is already approved and ready. It cannot "
            "be rejected now." % action_id)
    if action.get("status") == "rejected":
        return pick("Action #%d දැනටමත් reject කරලා." % action_id,
                    "Action #%d danatamath reject karala." % action_id,
                    "Action #%d is already rejected." % action_id)
    _update(action_id, status="rejected", decided=_stamp())
    return pick("හරි, action #%d reject කළා. මුකුත් publish/send "
                "වුණේ නැහැ." % action_id,
                "Hari, action #%d reject kala. Mukuth publish/send "
                "une na." % action_id,
                "Done, action #%d rejected. Nothing was "
                "published or sent." % action_id)


def list_text(lang=language.SINGLISH):
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    items = all_actions()
    if not items:
        return pick(
            "තාම actions නැහැ. Post එකක්/message එකක් draft "
            "කරන්න කියන්න, මම approval card එකක් හදන්නම්.",
            "Thama actions na. Post ekak/message ekak draft "
            "karanna kiyanna, mama approval card ekak hadannam.",
            "No actions yet. Ask me to draft a post/message "
            "and I'll make an approval card.")
    lines = [pick("Actions:", "Actions:", "Actions:")]
    for action in items[-20:]:
        lines.append("#%d [%s] %s: %s%s" % (
            action.get("id"), action.get("status"),
            _kind_label(action, lang), action.get("title", ""),
            (" -> %s" % action["target"])
            if action.get("target") else ""))
    lines.append(pick(
        "'action <අංකය> බලන්න' කියලා එකක් බලන්න. Approve "
        "කළාට publish/send වෙන්නේ නැහැ — copy/download කරලා "
        "ඔබම දාන්න ඕනේ.",
        "'action <ankaya> balanna' kiyala ekak balanna. Approve "
        "kalata publish/send wenne na - copy/download karala "
        "oyama danna one.",
        "Say 'action <number> balanna' to read one. Approving "
        "does not publish/send - you copy/download and post "
        "it yourself."))
    return "\n".join(lines)


def read_text(action, lang=language.SINGLISH):
    """Viewing an action: state its real status, never re-announce
    it as newly created, and only ask for approval when pending."""
    if action.get("status") == "approved_ready":
        return _ready_text(action, lang, already=True)
    if action.get("status") == "pending_approval":
        pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
        target = (" -> %s" % action["target"]) \
            if action.get("target") else ""
        return pick(
            "Action #%d [pending_approval] %s%s: %s\n\n%s\n\n"
            "මේක තාම publish/send වෙලා නැහැ. Approve ✅ හරි "
            "Reject ❌ හරි ඔබන්න, නැත්නම් 'action %d allow "
            "karanna' / 'action %d epa' කියන්න."
            % (action["id"], _kind_label(action, lang), target,
               action["title"], action["content"],
               action["id"], action["id"]),
            "Action #%d [pending_approval] %s%s: %s\n\n%s\n\n"
            "Meka thama publish/send wela na. Approve ✅ hari "
            "Reject ❌ hari obanna, nathnam 'action %d allow "
            "karanna' / 'action %d epa' kiyanna."
            % (action["id"], _kind_label(action, lang), target,
               action["title"], action["content"],
               action["id"], action["id"]),
            "Action #%d [pending_approval] %s%s: %s\n\n%s\n\n"
            "Not published or sent yet. Tap Approve ✅ or "
            "Reject ❌, or say 'action %d allow karanna' / "
            "'action %d epa'."
            % (action["id"], _kind_label(action, lang), target,
               action["title"], action["content"],
               action["id"], action["id"]))
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    return pick(
        "Action #%d [%s]: %s\n\n%s\n\nමේක publish/send වෙලා නැහැ."
        % (action["id"], action.get("status"), action["title"],
           action["content"]),
        "Action #%d [%s]: %s\n\n%s\n\nMeka publish/send wela na."
        % (action["id"], action.get("status"), action["title"],
           action["content"]),
        "Action #%d [%s]: %s\n\n%s\n\nThis was not published "
        "or sent."
        % (action["id"], action.get("status"), action["title"],
           action["content"]))
