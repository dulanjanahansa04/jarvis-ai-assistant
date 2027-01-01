# Gmail OAuth Auto-setup and Token Retrieval
import os

def setup_instructions():
    return (
        "Gmail OAuth setup karanna, Google Cloud Console eke credentials.json file ekak download karala core/ folder ekata danna. "
        "Eeta passe 'gmail auth' kiyala type karanna token eka ganna."
    )

def verify_setup():
    if os.path.exists("core/credentials.json"):
        return "Credentials found! Ready for OAuth flow."
    return "credentials.json not found in core/."
