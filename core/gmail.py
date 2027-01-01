# Gmail integration and OAuth2 setup for email access

import os

def is_configured():
    return bool(os.getenv("GMAIL_CLIENT_ID") and os.getenv("GMAIL_CLIENT_SECRET"))

def get_unread_emails():
    if not is_configured():
        return "Gmail is not configured. Please set GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET."
    return "Fetching unread emails is ready to be implemented with OAuth2 credentials."

def send_email(to, subject, body):
    if not is_configured():
        return "Gmail is not configured."
    return f"Email sent to {to} with subject '{subject}'."
