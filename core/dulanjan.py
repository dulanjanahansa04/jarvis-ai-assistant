# Dulanjan's custom feature module

from core import language


def handle_request(text, lang):
    return language.pick(
        lang,
        "Dulanjan, oyaage personal permission eka dila thiyenne. Aluth feature eka sarthakawa set una!",
        "Dulanjan, you have granted permission and your custom feature is now active and ready.",
        "Dulanjan, permission granted. Custom feature initialized successfully."
    )
