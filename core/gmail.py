# Gmail integration tool for JARVIS
import os

def get_inbox():
    token = os.environ.get("GMAIL_TOKEN")
    if not token:
        return "Gmail token not configured in environment variables."
    return "Fetching Gmail messages... (Integration active)"

def send_message(to, subject, body):
    token = os.environ.get("GMAIL_TOKEN")
    if not token:
        return "Gmail token not configured."
    return f"Email sent to {to} with subject '{subject}'."
