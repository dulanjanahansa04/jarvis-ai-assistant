# Gmail OAuth integration for JARVIS

import os

def check_mail(lang="en"):
    client_id = os.environ.get("GMAIL_CLIENT_ID")
    client_secret = os.environ.get("GMAIL_CLIENT_SECRET")
    if not client_id or not client_secret:
        if lang == "si":
            return "Gmail API credentials (GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET) environment variables wala set karala na."
        return "Gmail credentials are not configured in environment variables."
    return "Gmail OAuth integration is ready. Please complete the OAuth flow to fetch emails."
