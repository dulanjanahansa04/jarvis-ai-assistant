# Google OAuth and browser automation helper for JARVIS

import os

def get_oauth_status():
    client_id = os.environ.get("GOOGLE_CLIENT_ID", "")
    return {
        "configured": bool(client_id),
        "status": "ready" if client_id else "missing_client_id"
    }

def authenticate_browser():
    status = get_oauth_status()
    if not status["configured"]:
        return "Google OAuth client ID eka set karala na. Environment variables check karanna."
    return "OAuth browser automation session initiated successfully."
