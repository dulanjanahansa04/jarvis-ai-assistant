# Ow hadanna handler
from core import language

def handle_ow(lang):
    return language.pick(
        lang,
        "හරි Dulanjan, මම මේක හදන්න කටයුතු කරන්නම්.",
        "Hari Dulanjan, mama meka hadanna katayuthu karannam.",
        "Alright Dulanjan, I will proceed to build/fix this."
    )
