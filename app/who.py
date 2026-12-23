"""Who needs help: the user, or someone else? Decided in code, never by the AI. Text must be normalised."""

import re
from collections.abc import Iterable
from typing import Literal

from app.text import rule

Who = Literal["self", "other", "unclear"]

_BODY = (
    r"(?:(?:left|right|whole|own|entire) )?(?:breath\w*|chest|heart\w*|fever|pain|asthma|allergy|wound|cut|injury|bleeding|throat|neck|hands?|arms?|legs?|foot|feet|fingers?|thumb|head|face|nose|mouth|stomach|belly|back|eyes?|"
    r"lips?|tongue|wrists?|knees?|toes?|blood|pulse|water|labou?r|body|skin|lungs?|side|shoulder|ears?|thigh|palm|veins?)"
)
_KE_BODY = (
    r"(?:(?:left|right) )?(?:saans\w*|sans|sas|saas (?:nah|nhi|nai|phool|phul|ruk|band|atak|lene)\w*|dam|dum|seen[ae]|chh?aa?ti|dil|gal[ae]|haa?th|pair|paanv|sir|sar|pet|khoon|khun|"
    r"dhadkan|naak|kaan|aankh\w*|ungli\w*|jeebh|mu[nh]+|zubaan|body|tabiyat|kamar|bukhaa?r|dard|chot|ghaa?v|accident|eksident)"
)
_HI_BODY = r"(?:सांस\S*|दम|सीन[ाे]|छाती|दिल|गल[ाे]|हाथ|पैर|पांव|सिर|पेट|खून|धड़कन|नाक|कान|आंख\S*|उंगल\S*|जीभ|मुंह|तबीयत|कमर|बुखार|दर्द|चोट|घाव|[एऐ]क्स[ीि]डे(?:ं|न्)ट)"
_NOUN_EN = (
    r"(?:father|mother|dad|daddy|mom|mum|mummy|papa|brother|sister|son|daughter|wife|husband|child|children|kid|kids|baby|boy|girl|man|men|woman|women|lady|guy|person|people|"
    r"friend|uncle|aunt|aunty|grand\w+|grandpa|grandma|cousin|driver|rider|passenger|patient|victim|stranger|roommate)(?:'?s)?(?:-in-law)?"
)
_NOUN_HI = (
    r"(?:papa|pita\w*|maa|mummy|bhai\w*|behen|bhen|bahan|behan|didi|dadi|dada|nani|nana|chach[ai]|bet[aei]|bac+h+\w*|dost\w*|saheli|pati|patni|biwi|"
    r"saas(?! (?:nah|nhi|nai|phool|phul|ruk|band|atak|lene))|sasur|ladk\w+|aadmi\w*|aurat\w*|buzurg|padosi\w*)"
)
_NOUN_DEV = (
    r"(?:पापा|पिता\S*|मां|मम्मी|भाई|बहन|दीदी|दादी|दादा|नानी|नाना|चाचा|चाची|बेट[ाेी]|बच्च\S*|दोस्त|सहेली|पति|पत्नी|बीवी|सास|ससुर|लड़क\S+|आदमी|औरत|बुजुर्ग|पड़ोसी)"
)

_OTHER = (
    r"(?:he|she|they|his|her|hers|him|them|their|he's|she's|they're|some(?:one|body)|" + _NOUN_EN + "|" + _NOUN_HI + "|" + _NOUN_DEV
    + r"|woh|voh|wo|usk[aeio]|usne|use|unk[aeio]|unhe\w*|unhone|kisi|inko|isko|iski|iska|वह|वो|वे|उस\S*|उन\S*|किसी|इसको|इसकी|इसका)"
)
_SELF = (
    r"(?:i|i'm|im|i've|i'll|me|myself|we|us|my (?:own )?" + _BODY + r"|mere ko|mujh\w*|muje\w*|mu?jko|hum|hume\w*|hame\w*|main(?! (?:road|gate|market|door|bazaar|sadak|switch))|mai?ne|hoon|hun|"
    r"(?:mer[aei]|hamar[aei]) " + _KE_BODY + r"|मुझ\S*|मेरे को|मैं|मैंने|हमने|हम|हमें|हूं|(?:मेर[ाेी]|हमार[ाेी]) " + _HI_BODY + ")"
)
# "My teacher": someone, but we do not know the word, so it does not decide.
_MY_UNKNOWN = r"(?:my \w+|mer[aei] \w+|मेर[ाेी] \S+)"
_MARKER = rule(
    r"(?P<my_other>(?:my|our|mer[aei]|hamar[aei]|मेर[ाेी]|हमार[ाेी]) (?:\w+ )?(?:" + _NOUN_EN + "|" + _NOUN_HI + "|" + _NOUN_DEV + "))",
    "(?P<self>" + _SELF + ")", "(?P<other>" + _OTHER + ")", "(?P<unknown>" + _MY_UNKNOWN + ")",
)
# "I found him": the user is only a witness.
_WITNESS = rule(r"i (?:just |can |have )?(?:saw|see|found|find|think|thought|heard|hear|know|am with|am watching)(?! (?:i|i'm|im)\b)", r"i'm with", r"help me", r"tell me", r"(?:what|how) (?:do|can|should|must) i(?: do)?", r"can you help me", r"save (?:him|her|them)")
_VEHICLE = rule(r"(?:my|our|mer[aei]|hamar[aei]|मेर[ाेी]) (?:car|bike|scooter|scooty|auto|truck|cycle|gaa?di|कार|बाइक|स्कूटर|गाड़ी)")
# In Hinglish, "me" is another spelling of "mein" (in).
_HINGLISH = rule(r"hai", r"hain", r"ho", r"k[aeio]", r"nah(?:i|in)", r"nhi", r"rah[aei]", r"rh[aei]", r"ga(?:ya|yi|ye|i)", r"gy[aei]", r"dard", r"saans", r"hua", r"hui", r"aur")
_ME = rule(r"me")
# "An unconscious man", "bit me", "choking her".
_AFTER = rule(r"(?P<self>me|us|my " + _BODY + r")|(?P<other>him|them|(?:her|my|a|an|the|his|our)? ?(?:old |young |little |small )?" + _NOUN_EN + "|her)")


def _kind(marker: re.Match[str]) -> Who:
    if marker.lastgroup == "unknown":
        return "unclear"
    return "self" if marker.lastgroup == "self" else "other"


def _blank(pattern: re.Pattern[str], text: str) -> str:
    # Same length, so positions stay right.
    return pattern.sub(lambda found: "." * len(found[0]), text)


def _near(markers: list[re.Match[str]], text: str, sign: re.Match[str]) -> Who | None:
    after = _AFTER.match(text, sign.end() + 1) if text[sign.end() : sign.end() + 1] == " " else None
    if after:
        return "self" if after["self"] else "other"
    before = [m for m in markers if m.start() < sign.end()]
    if before:
        return _kind(before[-1])
    return _kind(markers[0]) if markers else None


def who_needs_help(text: str, signs: Iterable[tuple[str, re.Pattern[str]]]) -> Who:
    """signs: the danger rules that matched. Without signs, all person words together decide."""
    text = _blank(_VEHICLE, _blank(_WITNESS, text))
    if _HINGLISH.search(text):
        text = _blank(_ME, text)
    found: set[Who | None] = set()
    for name, pattern in signs:
        for sign in pattern.finditer(text):
            markers = list(_MARKER.finditer(text))
            if name == "childbirth":
                markers = [m for m in markers if not re.fullmatch(r"(?:the )?(?:baby|bac+h+\w*|बच्च\S*)", m[0])]
            who = _near(markers, text, sign)
            # "I can't find a pulse" is about someone else.
            if name == "no_heartbeat" and who == "self" and not re.search(r"\b(?:my|mer[ai])\b|मेर[ाी]", text):
                who = "other"
            # Nobody writes "unconscious" or "no pulse" about themselves.
            if who is None and name in ("no_heartbeat", "unconscious"):
                who = "other"
            found.add(who)
    if not found:
        found = {_kind(m) for m in _MARKER.finditer(text)}
    return found.pop() or "unclear" if len(found) == 1 else "unclear"
