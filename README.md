# JARVIS AI Assistant

A personal AI assistant being built in phases.

## Phase 1 (MVP) - text commands

Run it with Python 3 (no extra libraries needed yet):

```sh
python app.py
```

Example commands:

```text
help
time
remember my name is Dulanjan
what is my name
note buy milk tomorrow
notes
open youtube
search graphic design tips
exit
```

Facts and notes are saved locally in `data/user_memory.json`.
That file is git-ignored and must never be committed, because it
can contain personal information. Never commit secret keys either.

## Phase 2 - voice (offline)

```sh
pip install -r requirements-voice.txt
python voice.py
```

Press Enter, speak, and JARVIS answers in text and out loud.
Speech-to-text runs locally with faster-whisper (multilingual,
including Sinhala; it downloads a model once, then works offline).
Set `JARVIS_WHISPER_MODEL` to `tiny`/`base` for weaker computers or
`medium` for better accuracy. Spoken replies use the computer's own
voices via pyttsx3; Sinhala voices depend on the operating system.
Without the voice libraries, JARVIS explains what to install and
text mode keeps working.

## Reachable from anywhere

One JARVIS, many doors. All interfaces share `core/engine.py`, so
memory and commands are the same everywhere:

- Terminal: `python app.py`
- Other devices: `python server.py` exposes a small web API
  (`/health`, `/command`). It binds to this computer only by default.
  For other devices, set `JARVIS_TOKEN` and use a private network
  (e.g. Tailscale) or a secured cloud deployment with HTTPS -
  never expose it to the public internet unprotected.
- Future doors: WhatsApp/Telegram bots and a mobile/web chat page,
  all calling the same engine.
- Offline: the local copy keeps working without internet and can
  sync memory when a connection returns (planned).

### Cloud web version (phone-friendly)

`server.py` also serves a chat web page at `/`, with a microphone
button and spoken replies where the browser supports them, so JARVIS
can be used from a phone browser anywhere - no computer needed.

Deploy on Render (or any Docker host):
1. Create the account yourself; never share passwords or card
   details in chat or in this repository.
2. New Web Service -> connect this GitHub repository. The included
   `render.yaml` / `Dockerfile` are picked up automatically.
3. Set environment variable `JARVIS_TOKEN` to a long secret you
   invent. The server refuses to run publicly without it.
4. Deploy, open the HTTPS address on your phone, send a message,
   and enter the token when asked.

Note: free cloud disks are usually temporary, so memory saved on a
free instance can reset when it restarts. Persistent storage is the
next step before relying on cloud memory.

## Offline-first

JARVIS must keep working without internet. Core commands, memory and
notes are fully local and need no connection or API key. Only `open`
and `search` need internet; when offline, JARVIS says so and keeps
working. Later phases must follow the same rule: local speech-to-text
and a local AI model where possible, with online services only as an
optional extra, never a requirement.

## Self-healing

JARVIS must not crash when a bug happens while it runs on its own:

- A failing command is caught, logged to `data/logs/errors.log`
  (local only, git-ignored), and JARVIS keeps running.
- Known safe problems repair themselves: missing folders are
  recreated, and a corrupted memory file is backed up as
  `user_memory.corrupt-<time>.json` and replaced with a fresh one.
- The `diagnose` command runs a self-check and reports health.

Limits, honestly: JARVIS does not rewrite its own code unsupervised.
A future AI-assisted repair must propose a patch, run the tests,
keep a backup, and roll back if tests fail - with the owner's
approval before anything is applied or pushed.

## Roadmap

- Phase 2: offline voice input (local speech-to-text in `core/stt.py`)
  and spoken replies
- Phase 3: local AI model, reminders, calendar and email
- Phase 4: biometrics (`core/biometrics.py`) with careful security review
