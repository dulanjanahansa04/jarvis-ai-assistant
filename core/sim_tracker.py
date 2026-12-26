# SIM tracker (proposal #3, commit f9561fb) - honest version.
# The proposal invented a random tower/signal. JARVIS has no access
# to mobile operator/SIM location data, so it must never claim a
# location. Real options: Find My / Google Find My Device, operator.
from core import language

def locate_phone(lang):
    return language.pick(
        lang,
        "SIM එක හරහා phone එක හොයන්න මට බැහැ - mobile operator ලගේ location data වලට මට access නැහැ, බොරු tower එකක් කියන්නත් බැහැ. ඇත්තටම හොයන්න: iPhone නම් Find My, Android නම් Google Find My Device, නැත්නම් SIM operator එකට කතා කරන්න.",
        "SIM eka haraha phone eka hoyanna mata ba - mobile operator lage location data walata mata access na, boru tower ekak kiyannath ba. Aththatama hoyanna: iPhone nam Find My, Android nam Google Find My Device, nathnam SIM operator ekata katha karanna.",
        "I cannot locate a phone via SIM - I have no access to mobile operator location data and I will not invent a tower. Real options: Find My on iPhone, Google Find My Device on Android, or contact the SIM operator.")
