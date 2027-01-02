"""JARVIS version - the ONE source of truth.

Live bug 2026-12-26 (IMG_2278): Dulanjan asked "Oyage version
eka mokakda?" and the Gemini brain invented "JARVIS v1.0".
Version questions are now answered locally from here, and the
system prompt carries this exact version with a never-invent
rule. IMPORTANT: bump VERSION + UPDATED on EVERY release/
deploy (even a small fix), or the update-time answer goes stale
(interface test 2026-12-26 flagged exactly that).
"""

VERSION = "2.3"
UPDATED = "2027-01-02 06:05 Asia/Dubai"
STAGES = (
    "Stage 1 tools (search/weather/time/memory/reminders/proposal)",
    "Stage 2 documents (hadala download karanna)",
    "Stage 3 approval actions (draft -> approve -> copy-ready)",
    "Kali agent queue (Lankawe computer eka connect unama)",
    "WhatsApp door (Meta setup kalama WhatsApp eken katha karanna)",
    "Tor browser access (Tor haraha page/.onion kiyawanna, search karanna; read-only)",
)
