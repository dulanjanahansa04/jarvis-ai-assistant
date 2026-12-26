# SIM tracker (proposal #3, commit f9561fb) - honest version.
# The proposal invented a random tower/signal. JARVIS has no access
# to mobile operator/SIM location data, so it must never claim a
# location. Real options: Find My / Google Find My Device, operator.
from core import language

def why_code_cannot(lang):
    """'Ehema karanna puluwan code ekak hadanna kiuwe, ai karanne
    naththe?' (IMG_2283): code alone cannot grant SIM location.
    The data lives in the operator's network; only the operator
    can give access to it. Code without that access can only
    invent a fake location, which JARVIS must not do."""
    return language.pick(
        lang,
        "Code එකක් හදන්න පුළුවන්, ඒත් code එකෙන් SIM location data ලැබෙන්නේ නැහැ. ඒ data තියෙන්නේ mobile operator ගේ network එකේ; ඒක ගන්න operator ගේ official permission/access ඕනේ, ඒක code එකෙන් bypass කරන්න බැහැ. Permission නැතුව හදන code එකකින් පෙන්නන්න පුළුවන් බොරු location එකක් විතරයි - ඒක මම කරන්නේ නැහැ. ඇත්ත විදිය: phone එකේ owner ගේ permission එකත් එක්ක Find My / Google Find My Device, නැත්නම් operator ගේ official service එක. ඔයාගේම phone එක නම්, ඔයා permission දීලා location එක share කරන feature එකක් හදන්න පුළුවන්.",
        "Code ekak hadanna puluwan, eth code eken SIM location data labenne na. E data thiyenne mobile operator ge network eke; eka ganna operator ge official permission/access one, eka code eken bypass karanna ba. Permission nathuwa hadana code ekakin pennanna puluwan boru location ekak witharai - eka mama karanne na. Aththa widiya: phone eke owner ge permission ekath ekka Find My / Google Find My Device, nathnam operator ge official service eka. Oyagema phone eka nam, oya permission dila location eka share karana feature ekak hadanna puluwan.",
        "I can write code, but code alone does not give SIM location data. That data lives in the mobile operator's network; getting it needs the operator's official permission/access, which code cannot bypass. Code written without that access could only show a fake location, and I will not do that. The real ways are Find My / Google Find My Device with the phone owner's permission, or the operator's official service. For your own phone, a feature where you give permission and share its location can be built.")


def locate_phone(lang):
    return language.pick(
        lang,
        "SIM එක හරහා phone එක හොයන්න මට බැහැ - mobile operator ලගේ location data වලට මට access නැහැ, බොරු tower එකක් කියන්නත් බැහැ. ඇත්තටම හොයන්න: iPhone නම් Find My, Android නම් Google Find My Device, නැත්නම් SIM operator එකට කතා කරන්න.",
        "SIM eka haraha phone eka hoyanna mata ba - mobile operator lage location data walata mata access na, boru tower ekak kiyannath ba. Aththatama hoyanna: iPhone nam Find My, Android nam Google Find My Device, nathnam SIM operator ekata katha karanna.",
        "I cannot locate a phone via SIM - I have no access to mobile operator location data and I will not invent a tower. Real options: Find My on iPhone, Google Find My Device on Android, or contact the SIM operator.")
