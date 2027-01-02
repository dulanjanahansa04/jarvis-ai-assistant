# Headless browser and Selenium automation setup for Gmail automated login and OAuth flow
import os

def is_selenium_available():
    try:
        import selenium
        return True
    except ImportError:
        return False

def get_browser_status(lang='en'):
    available = is_selenium_available()
    if available:
        return "Selenium is installed and ready for headless browser automation."
    return "Selenium is not installed in the current Python environment."
