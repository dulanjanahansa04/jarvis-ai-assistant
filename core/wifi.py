# WiFi tool module for JARVIS

import subprocess
import platform


def status():
    system = platform.system()
    try:
        if system == "Windows":
            res = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True, text=True, timeout=5)
            return res.stdout.strip() or "No WiFi interface found."
        elif system == "Darwin":
            res = subprocess.run(["networksetup", "-getairportnetwork", "en0"], capture_output=True, text=True, timeout=5)
            return res.stdout.strip() or "No airport network found."
        else:
            res = subprocess.run(["nmcli", "dev", "wifi"], capture_output=True, text=True, timeout=5)
            return res.stdout.strip() or "No wifi found via nmcli."
    except Exception as e:
        return f"Could not retrieve WiFi status: {e}"
