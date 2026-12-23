"""Known calm words. A message is "small" only if every word in it is on a list. Text must be normalised."""

import re

from app.text import normalise, rule


def _words(text: str) -> frozenset[str]:
    return frozenset(normalise(text).split())


def _split(text: str) -> list[str]:
    # Only plain punctuation is ignored. An emoji or any other sign counts as an unknown word.
    return re.sub(r"[\s.,!?;:\"()।-]+", " ", text.replace("'", "")).split()


_COMMON = """
a the my our is are was its it and only just small little minor tiny slight slightly bit some with has
mera meri mere hamara hamari ka ki ke se mein aur bas sirf thoda thodi sa si halka halki chhota chhoti hai hain ho hua hui tha thi
gaya gayi gaye gya gyi gai aa aaya aayi raha rahi
मेरा मेरी मेरे हमारा हमारी का की के से में और बस सिर्फ थोड़ा थोड़ी सा सी हल्का हल्की छोटा छोटी है हैं हो हुआ हुई था थी गया गई गयी गए आ आया आई रहा रही
"""

# ---------- Vehicle damage ----------

_VEHICLE = r"(?:car|bike|scooter|scooty|auto|motorcycle|gaa?di|कार|बाइक|स्कूटर|स्कूटी|ऑटो|मोटरसाइकिल|गाड़ी)"
_THING = r"(?:wall|pole|tree|divider|gate|fence|pillar|railing|pothole|deewar|diwar|divar|khamb[ae]|khambh[ae]|ped|दीवार|खंभ[ाे]|पेड़|गेट|डिवाइडर)"
DAMAGE_WORDS = _words(_COMMON + """
car bike scooter scooty auto motorcycle gaadi gadi parked new
wall pole tree divider gate fence pillar railing pothole deewar diwar divar khamba khambe khambha khambhe ped
hit bumped into takra takraya takrayi takrai of on has have got there now
broken broke cracked crack damaged damage dent dents dented bent scratch scratched scratches toot tut toota tooti dent kharonch pad
mirror mirrors bumper headlight taillight light lights indicator door doors paint windshield windscreen window bonnet number plate glass sheesha shisha darwaza
कार बाइक स्कूटर स्कूटी ऑटो मोटरसाइकिल गाड़ी दीवार खंभा खंभे पेड़ गेट डिवाइडर टकरा टकराया टकराई टकराकर टूट टूटा टूटी डेंट खरोंच पड़ शीशा बंपर लाइट हेडलाइट दरवाज़ा पेंट
""")
_DAMAGED = rule(
    r"broken?", r"broke", r"crack(?:ed)?", r"damaged?", r"dent(?:s|ed)?", r"bent", r"scratch(?:ed|es)?", r"t(?:oo|u)t(?:a|i)?", r"kharonch", r"टूट[ाी]?", r"डेंट", r"खरोंच",
)
_PART = r"(?:bumper|mirror|side mirror|headlight|taillight|light|indicator|door|paint|windshield|windscreen|window|bonnet|number plate|glass)"
# The vehicle must be what the message is about: "I was hit by a car" is never damage only.
_ABOUT_VEHICLE = re.compile(
    normalise(r"^(?:the " + _PART + r" (?:of|on) )?(?:(?:my|our|the|a|mer[aei]|hamar[ai]|मेर[ाेी]|हमार[ाी]) )?(?:parked |new )?") + rule(_VEHICLE).pattern + normalise(r"(?! (?:se|ne|ko|से|ने|को) )")
)
_CRASH = rule(r"hit", r"bumped", r"takra\w*", r"टकरा\S*")
_CRASH_WITH_THING = rule(r"(?:hit|bumped)(?: into)? (?:(?:a|the|my|our) )?(?:small )?" + _THING, _THING + r" se takra\w*", _THING + r" से टकरा\S*")
_SIDE = re.compile(r"\b(?:side|rear view|left|right) mirror\b|\b(?:head|tail|back|rear) lights?\b")


def only_vehicle_damage(text: str) -> bool:
    """True only if the message clearly describes vehicle damage and every other word is calm."""
    text = _SIDE.sub("mirror", text.strip())
    if not _ABOUT_VEHICLE.match(text) or not _DAMAGED.search(text):
        return False
    if len(rule(_VEHICLE).findall(text)) != 1:  # A second vehicle can have a rider.
        return False
    if len(_CRASH.findall(text)) != len(_CRASH_WITH_THING.findall(text)):  # It may have hit a person.
        return False
    return DAMAGE_WORDS.issuperset(_split(text))


# ---------- Small cuts ----------

CUT_WORDS = _words(_COMMON + """
i on from while his her son daughter left right at by accident accidentally myself
cut scratch scratched scrape scraped graze grazed nick nicked blood bleeding bleed bleeds
finger thumb toe hand foot knee broken glass paper kitchen knife razor shaving shave chopping cutting cooking onion onions vegetable vegetables fruit potato potatoes tomato tomatoes
kat kata kati kaatte katte waqt samay karte ungli angutha angoothe haath hath pair paanv ghutna ghutne kharoch kharonch lagi laga lag chhil nikal nikla nikli beh bah khoon khun pe par
kaanch sabzi sabji pyaaz pyaz khana banate chaku chaaku rasoi bete beti
कट कटा कटी काटते वक्त समय करते उंगली अंगूठा अंगूठे हाथ पैर पांव घुटना घुटने खरोंच लगी लगा लग छिल निकल निकला बह खून पर कांच सब्ज़ी सब्जियां प्याज़ खाना बनाते चाकू रसोई शेविंग बेटे बेटी
""")
# Glass is calm only as the thing that made the cut, not when it may still be in the wound.
_GLASS_CUT_ME = rule(
    r"(?:with|on|from|by) (?:a |some |the )?(?:small )?(?:broken )?glass", r"(?:toot[ae] )?kaa?nch se", r"कांच से", r"^broken glass (?=cut my)",
)
_GLASS = rule(r"glass", r"kaa?nch", r"कांच")
_CUT_BY_SOMEONE = re.compile(r"(?<!son )(?<!daughter )\bcut (?:his|her)\b|\b(?:son|daughter|bete ne|beti ne)(?: \w+)? cut my\b")


def only_calm_cut_words(text: str) -> bool:
    if _GLASS.search(_GLASS_CUT_ME.sub(" ", text)) or _CUT_BY_SOMEONE.search(text):
        return False
    return CUT_WORDS.issuperset(_split(text))
