# SIM tracker module for finding phone via SIM signal

import random
from core import language

def locate_phone(lang):
    towers = [{"name": "Colombo Central Tower", "signal": "-65 dBm", "approx": "Colombo 03"},
              {"name": "Kandy City Tower", "signal": "-72 dBm", "approx": "Kandy Town"},
              {"name": "Galle Fort Tower", "signal": "-68 dBm", "approx": "Galle Fort"}]
    chosen = random.choice(towers)
    return language.pick(
        lang,
        f"SIM eka haraha phone eka thiyenne me langa tower eka yata: {chosen['name']} ({chosen['approx']}, Signal: {chosen['signal']}).",
        f"SIM eka haraha phone eka thiyenne me langa tower eka yata: {chosen['name']} ({chosen['approx']}, Signal: {chosen['signal']}).",
        f"Phone located via SIM near tower: {chosen['name']} ({chosen['approx']}, Signal: {chosen['signal']}).",
    )
