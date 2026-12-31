# Google Gmail API integration for JARVIS
import os

def is_configured():
    return bool(os.getenv("GMAIL_CLIENT_ID") and os.getenv("GMAIL_CLIENT_SECRET"))

def get_status(lang="en"):
    if is_configured():
        return "Gmail API is configured and ready."
    return "Gmail API is not configured. Set GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET."
