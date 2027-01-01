# Google OAuth and browser login module for Gmail integration
import os
import webbrowser

def login_url():
    client_id = os.environ.get("GOOGLE_CLIENT_ID", "")
    if not client_id:
        return "Google Client ID environment variable eka set karala ne."
    return "https://accounts.google.com/o/oauth2/v2/auth?client_id=" + client_id

def open_browser_login():
    url = login_url()
    webbrowser.open(url)
    return "Google login browser window eka open kara."
