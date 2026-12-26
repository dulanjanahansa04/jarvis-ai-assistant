# WiFi tool module for JARVIS (proposal #2, wired by Rocky).
# Honest limit: this runs on the SERVER, so on Render there is no
# WiFi hardware/tool at all. Never show Dulanjan a raw OS error
# ("[Errno 2] No such file or directory: 'nmcli'") - plain words.

import platform
import subprocess

_NO_TOOL = ("Me server eke WiFi balanna widiyak na "
            "(cloud server ekak, WiFi hardware ekak na).")


def status():
    system = platform.system()
    if system == "Windows":
        cmd = ["netsh", "wlan", "show", "interfaces"]
    elif system == "Darwin":
        cmd = ["networksetup", "-getairportnetwork", "en0"]
    else:
        cmd = ["nmcli", "dev", "wifi"]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True,
                             timeout=5)
    except (FileNotFoundError, OSError, subprocess.TimeoutExpired):
        return _NO_TOOL
    out = (res.stdout or "").strip()
    return out or _NO_TOOL
