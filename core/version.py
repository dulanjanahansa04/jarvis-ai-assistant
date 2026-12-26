"""JARVIS version - the ONE source of truth.

Live bug 2026-12-26 (IMG_2278): Dulanjan asked "Oyage version
eka mokakda?" and the Gemini brain invented "JARVIS v1.0".
Version questions are now answered locally from here, and the
system prompt carries this exact version with a never-invent
rule. Bump VERSION + UPDATED on every shipped stage.
"""

VERSION = "1.3"
UPDATED = "2026-12-26 22:37 Asia/Dubai"
STAGES = (
    "Stage 1 tools (search/weather/time/memory/reminders/proposal)",
    "Stage 2 documents (hadala download karanna)",
    "Stage 3 approval actions (draft -> approve -> copy-ready)",
    "Kali agent queue (Lankawe computer eka connect unama)",
)
