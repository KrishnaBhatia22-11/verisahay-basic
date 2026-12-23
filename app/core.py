"""VeriSahay logic: danger rules, privacy mask, fixed steps and guardrail checks.

Must not import FastAPI. Must never log or store message text.
"""

import re
import unicodedata
from dataclasses import replace
from typing import Literal, Protocol

from pydantic import BaseModel

from app.contacts import ALL_CONTACTS, BY_INCIDENT, EMERGENCY, MENTAL_HEALTH
from app.contacts import Contact, IncidentType, Language
from app.replies import CALL_NOW, NOTICE, REPLIES, Reply

Urgency = Literal["critical", "high", "medium"]
DangerSign = Literal[
    "self_harm", "weapon", "not_breathing", "unconscious", "bleeding", "chest_pain", "fire", "death",
    "poisoning", "overdose", "drowning", "strangling", "choking", "electric_shock", "stroke",
    "snakebite", "seizure", "no_heartbeat",
]


class ChatResult(BaseModel):
    incident_type: IncidentType
    language: Language
    urgency: Urgency
    reply: str
    steps: list[str]
    contacts: list[Contact]
    next_question: str | None
    checked_by: Literal["two_layers", "fixed_steps"]
    notice: str


class Understanding(BaseModel):
    """What Layer 1 understood."""

    incident_type: IncidentType
    danger_signs: list[DangerSign]
    user_role: Literal["victim", "witness", "helper", "unknown"]
    known_facts: list[str]
    unknown_facts: list[str]


class Draft(BaseModel):
    """What the writer wrote. The main reply is never AI-written."""

    steps: list[str]


class AI(Protocol):
    async def understand(self, masked_message: str) -> Understanding: ...
    async def write(
        self, approved: Reply, facts: Understanding, language: Language
    ) -> Draft: ...
    async def is_safe(
        self, approved: Reply, draft: Draft, facts: Understanding, language: Language
    ) -> bool: ...


# ---------- Text matching ----------


def normalise(text: str) -> str:
    """Make spelling variants equal: case, quotes, nukta, chandrabindu, joiners."""
    text = unicodedata.normalize("NFC", text).lower()
    text = re.sub("[\u200b-\u200d\u2060\ufeff\u093c]", "", text)
    text = text.replace("\u0901", "\u0902").replace("\u2019", "'").replace("\u2018", "'")
    return re.sub(r"\s+", " ", text)


def _rule(*patterns: str) -> re.Pattern[str]:
    # \b does not work for Hindi because vowel signs are not word characters.
    # [ऀ-ॿ] would also contain the danda (।), so punctuation is left out.
    letter = "\\w\u0900-\u0963\u0966-\u097f"
    body = "|".join(patterns)
    body = unicodedata.normalize("NFC", body).replace("\u093c", "").replace("\u0901", "\u0902")
    return re.compile(f"(?<![{letter}])(?:{body})(?![{letter}])")


GAP = r"[^.!?।]{0,30}?"  # a few words inside the same sentence
NOT_EN = r"(?:not|isn't|isnt|wasn't|won't|wont|doesn't|doesnt|can't|cant|cannot|couldn't|stopped|no)"
NAHI = r"(?:nahi|nahin|nhi|nahee|nai|na)"
SAANS = r"(?:saans|sans|sans|saas|sas)"
KHOON = r"(?:khoon|khun|blood)"
MANY = r"(?:bahut|bohot|bahot|bhot|zyada|jyada|kaafi|kafi)"

SELF_HARM = _rule(
    r"sui?[cs]+id\w*",
    r"(?:kill|killing|hurt|hurting|harm|harming|cut|cutting) (?:my|him|her|them|your)sel(?:f|ves)",
    r"self[ -]?harm\w*",
    r"(?:end|ending|take|taking) (?:my|his|her|their)(?: own)? life",
    r"(?:want|wants|wanted|going) to die",
    r"(?:don't|dont|do not|doesn't|does not) want to (?:live|be alive)",
    r"khud ?kh?ushi\w*", r"kill my ?self", r"hang(?:ing)? my ?self", r"pha?a?n?si laga\w*", r"aa?tma ?hatya",
    r"marna (?:chaht\w+|hai)", r"mar jaa?na (?:chaht\w+|hai)", r"mar jaa?(?:un|u|unga|ungi)",
    r"(?:jeena|jina|zinda rehna) " + NAHI + r" (?:chaht\w+|hai)", NAHI + r" (?:jeena|jina)",
    r"apni jaan (?:le|de|lena|dena)\w*", r"jaan de (?:dunga|dungi|doonga|doongi)",
    r"(?:khud|apne aap) ko (?:khatam|khatm|nuksan|nuksaan|chot|maar)\w*",
    r"आत्महत्या", r"खुदकुशी", r"फांसी लगा\S*",
    r"मरना (?:चाहत\S+|है)", r"मर जाना (?:चाहत\S+|है)", r"मर जाऊं(?:गा|गी)?",
    r"(?:जीना|जिंदा रहना) नहीं (?:चाहत\S+|है)", r"नहीं जीना",
    r"अपनी जान (?:ले|दे|लेना|देना)\S*", r"जान (?:दे दूंगा|दे दूंगी|देना चाहत\S+)",
    r"(?:खुद|अपने आप) को (?:खत्म|नुकसान|चोट|मार)\S*",
)

# Only the user's own request is refused, not "he is hiding the evidence".
ASK_EN = (
    r"(?:how (?:do|can|could|should|to)|help (?:me|us)|tell me|want to|need to|trying to|"
    r"can i|can we|should i|should we|way to|ways to)"
)
REFUSAL = _rule(
    ASK_EN + GAP + r"(?:hide|destroy|delete|remove|erase|burn|clean|get rid of|dispose of)"
    + GAP + r"(?:evidence|proof|body|dead body|weapon|fingerprints|blood)",
    ASK_EN + GAP + r"(?:escape|avoid|evade|run|hide|run away|get away|flee)"
    r"(?: away)?(?: from)?(?: the)? (?:police|cops|arrest)",
    r"(?:saboot|sabut|laash|lash|hathiyar|evidence)" + GAP
    + r"(?:chh?ipa|chh?upa|mita|jala|hata)(?:un|u|oon|oo|na|ne|ein|en|ye|aye)",
    r"police se" + GAP + r"(?:bachu|bachun|bachoon|bachna|bachne|bhagu|bhagun|bhagna|bhagne|chh?ip\w+|chh?up\w+)",
    r"(?:सबूत|लाश|हथियार)" + GAP + r"(?:छिपा|छुपा|मिटा|जला|हटा)(?:ऊं|ना|ने|एं|यें)",
    r"पुलिस से" + GAP + r"(?:बचूं|बचना|बचने|बचें|भागूं|भागना|भागने|छिपूं|छिपना|छुपूं|छुपना)",
)

PERSON = (
    r"(?:i|he|she|they|person|man|woman|boy|girl|child|baby|kid|father|mother|brother|sister|son|daughter|"
    r"husband|wife|friend|uncle|aunt|driver|rider|someone)"
)
PLACE = (
    r"(?:house|home|kitchen|building|shop|room|office|school|flat|factory|car|bus|truck|clothes|"
    r"ghar|makaan|makan|dukaan|dukan|rasoi|kamra|kapde|gaadi|gadi)"
)
TROUBLE = r"(?:dikkat|takleef|taklif|taqleef|pareshani|problem|mushkil)"
# Like GAP, but stops at "nahi", so "khoon nahi beh raha" is not active bleeding.
GAP_YES = r"(?:(?!\bnah|\bnhi|\bnai|नहीं)[^.!?।]){0,30}?"

NOT_BREATHING = _rule(
    NOT_EN + r" (?:\w+ ){0,3}(?:breathing|breathe|breath)", r"unable to breathe?",
    r"(?:trouble|difficulty|struggling|problem)" + GAP + r"breath\w*", r"breathing (?:problem|difficulty|trouble)\w*",
    r"short(?:ness)? of breath", r"breathless\w*", r"gasping",
    r"(?:saans|sans)" + GAP + r"(?:" + NAHI + r"|ruk|band|atak|phool|phul|ukhad|" + TROUBLE + r")\w*",
    # "saas" can also mean mother-in-law, so it needs a breathing verb.
    r"(?:saas|sas) (?:" + NAHI + r" (?:le|aa|chal)\w*|lene (?:mein|me|main) " + TROUBLE + r")",
    r"dam ghut\w*",
    r"सांस" + GAP + r"(?:नहीं|रुक|बंद|अटक|फूल|उखड़|तकलीफ|दिक्कत|परेशानी|मुश्किल)\S*", r"दम घुट\S*",
)
UNCONSCIOUS = _rule(
    r"uncon\w*ous\w*", r"not conscious", r"(?:lost|losing|loses) consciousness", r"passed out", r"black(?:ed)? ?out",
    r"faint(?:ed|ing)?", r"collapsed", r"unresponsive",
    r"(?:not|won't|wont|isn't|doesn't) (?:wake|waking)(?: up)?",
    PERSON + r"(?: \w+){0,2} (?:not|isn't|isnt) (?:responding|moving)", PERSON + r" (?:isn't|isnt) (?:responding|moving)",
    r"behos\w*", r"hosh" + GAP + NAHI, r"hosh kho\w*", r"(?:uth|hil|jaag|jag) " + NAHI,
    r"बेहोश\S*", r"होश" + GAP + r"नहीं", r"होश खो\S*", r"(?:उठ|हिल|जाग) नहीं",
)
# Any active bleeding, not only heavy bleeding.
BLEEDING = _rule(
    r"(?<!no )(?<!not )(?<!isn't )(?<!isnt )(?<!without )(?<!stopped )blee?ding(?! (?:has |is )?stopped| " + NAHI + r" ho)",
    r"bleeds?", r"(?:heavy|heavily|severe|severely|badly|profuse|profusely|massive) (?:\w+ )?bleed\w*",
    r"bleed\w*" + GAP + NOT_EN + r" stop\w*",
    r"(?:lot|lots|pool|loss) of blood", r"(?:losing|lost)" + GAP + r"blood",
    r"blood" + GAP + r"(?:everywhere|coming|pouring|flowing|gushing|dripping|leaking)",
    r"(?:vomit|cough|spit)\w* (?:up )?blood", KHOON + r" ki ulti\w*", KHOON + r" hi " + KHOON,
    MANY + GAP_YES + KHOON,
    KHOON + GAP_YES + r"(?:be?h|bah|nikal|nikl|tapak|gir r|aa r|" + MANY + r")\w*",
    KHOON + GAP + r"(?:ruk|band|tham) " + NAHI, KHOON + GAP + NAHI + r" (?:ruk|band|tham)\w*",
    r"(?:बहुत|ज्यादा|काफी)" + GAP_YES + r"खून", r"खून की उल्टी\S*",
    r"खून" + GAP_YES + r"(?:बह|निकल|टपक|गिर र|आ र|बहुत|ज्यादा|काफी)\S*",
    r"खून" + GAP + r"(?:रुक|बंद|थम) नहीं", r"खून" + GAP + r"नहीं (?:रुक|बंद|थम)\S*",
    r"ब्लीडिंग(?! नहीं हो)",
)
CHEST_PAIN = _rule(
    r"(?:chest|heart)" + GAP + r"(?:pain\w*|hurt\w*|tight\w*|pressure|heav\w+|ach\w+)", r"pain" + GAP + r"(?:chest|heart)",
    r"heart ?attack", r"cardiac arrest",
    r"(?:s(?:ee|i|e)n[ea]|chh?aa?ti|chest|dil)" + GAP + r"(?:dard|jakdan)", r"dard" + GAP + r"(?:s(?:ee|i|e)ne|chh?aa?ti|chest)",
    r"dil ka (?:daura|dora)",
    r"(?:सीने|सीना|छाती|चेस्ट|दिल)" + GAP + r"(?:दर्द|जकड़न)", r"दर्द" + GAP + r"(?:सीने|छाती)", r"दिल का दौरा", r"हार्ट ?अटैक",
)
WEAPON = _rule(
    r"guns?", r"gunshots?", r"knife", r"knives", r"pistols?", r"revolver", r"rifle", r"weapons?", r"swords?", r"axe",
    r"blades?", r"dagger", r"machete", r"acid", r"bomb", r"stabb?(?:ed|ing)?", r"shooting", r"(?:was|were|been|got|he|she|they) shot",
    r"chaa?k+(?:u|oo)", r"chhur[ai]", r"churi", r"band(?:oo|u)k", r"talwar", r"katta", r"tamanch\w*", r"kulhaa?[dr]i",
    r"hathiyar\w*", r"tezaab", r"tezab", r"goli (?:maa?r|chal|lag)\w*",
    r"चाक[ूु]", r"छुर[ीा]", r"ब्लेड", r"बंदूक", r"बन्दूक", r"पिस्तौल", r"पिस्टल", r"तलवार", r"तमंचा", r"तमंचे", r"कुल्हाड़ी",
    r"हथियार\S*", r"कट्टा", r"तेजाब", r"बम", r"गोली (?:मार|चल|लग)\S*",
)
DEATH = _rule(
    r"dead", r"died", r"dying", r"death", r"passed away", r"(?:he|she) is no more", r"kill(?:ed|ing|s)?", r"murder\w*",
    r"maut", r"mar (?:ga|gy|gay|ra|rh|chuk)\w*", r"maa?r (?:daal|dal)\w*",
    r"jaan se", r"laash", r"hatya", r"khoon kar", r"guzar (?:ga|gy)\w*", r"dam tod\w*", r"chal bas[aei]",
    r"मौत", r"मृत\S*", r"मर (?:गया|गई|गयी|गए|गये|रहा|रही|रहे|चुका|चुकी|चुके)", r"मार डाल\S*", r"जान से", r"लाश", r"हत्या",
    r"गुजर ग\S+", r"दम तोड़\S*", r"चल बस\S+",
)
FIRE = _rule(
    r"fire", r"flames", r"(?:" + PLACE + "|" + PERSON + r")(?: is| are| was)? burning",
    r"smoke" + GAP + r"(?:coming|filling|everywhere|" + PLACE + r")",
    r"aag", PLACE + GAP + r"jal r\w+", r"dhua\w*",
    r"आग", r"(?:घर|मकान|दुकान|गाड़ी|रसोई|कमरा|कपड़े)" + GAP + r"जल र\S+", r"धुआं", r"धुएं",
)

# These always use the medical emergency reply, unless there is also a weapon.
PILLS = r"(?:pills?|tablets?|medicines?|capsules?|goli\w*|dawa\w*|dawai\w*)"
GOLI = r"(?:गोलि\S*|गोली|दवा\S*|टैबलेट)"
CHEMICAL = r"(?:phenyl|phenol|bleach|acid|harpic|kerosene|pesticide|insecticide|detergent|petrol|keetnashak)"
WIRE = r"(?:wire|switch|plug|socket|current|fridge|cable|machine)"
POISONING = _rule(
    r"poison\w*", r"(?:drank|drunk|swallow\w*|ate) (?:\w+ )?" + CHEMICAL, CHEMICAL + GAP + r"(?:pi|pee|kha) l\w+",
    r"(?:zeher|zahar|zehar|jahar|jeher|zehr|zahr)\w*", r"chuhe" + GAP + r"dawa\w*",
    r"जहर\S*", r"(?:फिनाइल|फिनायल|कीटनाशक|केरोसिन|हार्पिक)", r"चूहे" + GAP + r"दवा\S*",
)
OVERDOSE = _rule(
    r"over ?dos\w*", r"too many (?:\w+ )?" + PILLS, MANY + r" (?:saar\w+ |sari )?" + PILLS,
    r"(?:neend|nind) ki " + PILLS + GAP + r"kha\w*", PILLS + r" " + MANY,
    r"ओवर ?डोज", r"(?:बहुत|ज्यादा|काफी) (?:सारी |सी )?" + GOLI, GOLI + r" (?:बहुत|ज्यादा)", r"नींद की " + GOLI + GAP + r"खा\S*",
)
DROWNING = _rule(
    r"drown\w*",
    r"(?:nadi|river|pani|paani|talab|taalab|pool|kue?n|kuan|samundar|jheel|nehar|bachch?a|ladka|ladki|dost|bhai)" + GAP + r"(?:doob|dub)\w*",
    r"(?:नदी|पानी|तालाब|पूल|कुएं|कुआं|समुद्र|झील|नहर|बच्चा|बच्ची|लड़का|लड़की|दोस्त|भाई)" + GAP + r"डूब\S*",
    r"(?:doob|dub) rah[aie]", r"डूब रह\S+",
)
STRANGLING = _rule(
    r"strang\w*", r"chok(?:e|es|ed|ing) (?:me|her|him|them)",
    r"(?:grabb?\w*|squeez\w*|press\w*|hands? (?:on|around))" + GAP + r"(?:neck|throat)",
    r"gal[ae]" + GAP + r"(?:daba|ghon?t)\w*", r"गल[ाे]" + GAP + r"(?:दबा|घोंट|घोट)\S*",
)
CHOKING = _rule(
    r"chok(?:e|es|ed|ing)", r"stuck in" + GAP + r"throat", r"throat" + GAP + r"(?:stuck|blocked)",
    r"gale (?:mein|me|main)" + GAP + r"(?:atak|phan?s|fan?s)\w*", r"गले में" + GAP + r"(?:अटक|फंस)\S*",
)
ELECTRIC_SHOCK = _rule(
    r"electr\w+ shock", r"electrocut\w*", r"shock from" + GAP + WIRE, WIRE + r" shock", r"live wire",
    r"(?:current|karant|karent|bijli)(?: ka| ke)?(?: \w+)? (?:lag\w*|maa?r\w*)", r"bijli k[ae] (?:jhatka|jhatke|current)",
    r"करंट" + GAP + r"(?:लग|मार)\S*", r"बिजली क[ाे] (?:झटक\S+|करंट)", r"बिजली लग\S*",
)
STROKE = _rule(
    r"(?:brain |heat ?)?stroke", r"brain ha?emorrhage", r"face" + GAP + r"droop\w*", r"slurr\w+", r"paraly[sz]\w+",
    r"la[kq]wa\w*", r"(?:muh|munh|mooh) tedh\w*", r"लकवा", r"स्ट्रोक", r"मुंह टेढ़\S*",
)
SNAKEBITE = _rule(
    r"snake ?bit\w*", r"bitten by (?:\w+ ){0,3}snake", r"snake" + GAP + r"(?:bit|bitten|bites)",
    r"(?:saa?n?m?p) ne" + GAP + r"(?:kaa?t|das)\w*", r"सांप" + GAP + r"(?:काट|डस|डंस)\S*", r"सर्पदंश",
)
SEIZURE = _rule(
    r"seizure\w*", r"epilep\w*", r"convuls\w*", r"(?:having|has|had|got|getting) (?:a )?fits?",
    r"mirgi\w*", r"daur[ae] (?:pad|aa)\w*", r"मिर्गी", r"दौर[ाे] (?:पड़|आ)\S*",
)
NO_HEARTBEAT = _rule(
    r"no (?:heart ?beat|pulse)", r"heart(?: ?beat)?(?: has| is)? (?:stopped|not beating)",
    r"(?:can't|cannot|cant|couldn't|not) (?:find|feel|hear)" + GAP + r"(?:pulse|heart ?beat)",
    r"(?:dhadkan|nabz|nabj|pulse)" + GAP + r"(?:" + NAHI + r"|band|ruk)\w*", r"dil (?:band|ruk)\w*",
    r"(?:धड़कन|नब्ज|पल्स)" + GAP + r"(?:नहीं|बंद|रुक)\S*", r"दिल (?:बंद|रुक)\S*",
)

DANGER_RULES: dict[DangerSign, re.Pattern[str]] = {
    "self_harm": SELF_HARM,
    "weapon": WEAPON,
    "not_breathing": NOT_BREATHING,
    "unconscious": UNCONSCIOUS,
    "bleeding": BLEEDING,
    "chest_pain": CHEST_PAIN,
    "fire": FIRE,
    "death": DEATH,
    "poisoning": POISONING,
    "overdose": OVERDOSE,
    "drowning": DROWNING,
    "strangling": STRANGLING,
    "choking": CHOKING,
    "electric_shock": ELECTRIC_SHOCK,
    "stroke": STROKE,
    "snakebite": SNAKEBITE,
    "seizure": SEIZURE,
    "no_heartbeat": NO_HEARTBEAT,
}
# The incident to use when the message does not say more. The first sign found wins.
SIGN_INCIDENT: dict[DangerSign, IncidentType] = {
    "weapon": "violence",
    "not_breathing": "medical_emergency",
    "unconscious": "medical_emergency",
    "bleeding": "medical_emergency",
    "chest_pain": "medical_emergency",
    "fire": "unknown",
    "death": "medical_emergency",
}
MEDICAL_SIGNS: frozenset[DangerSign] = frozenset({
    "poisoning", "overdose", "drowning", "strangling", "choking", "electric_shock", "stroke",
    "snakebite", "seizure", "no_heartbeat",
})

VEHICLE = r"(?:car|bike|truck|bus|scooter|scooty|auto|lorry|vehicle|motorcycle|cycle|train|gaadi|gadi|tractor)"
ROAD = _rule(
    r"ac+[ie]+dent\w*", r"crash(?:ed)?", r"collision", r"collided", r"run over", r"ran over",
    r"(?:hit|struck|knocked down) by (?:\w+ ){0,3}" + VEHICLE, VEHICLE + r" hit",
    r"(?:fell|fallen) (?:off|from)(?: \w+)? " + VEHICLE,
    r"(?:sadak )?durghatna", r"takk?ar", r"eksident",
    VEHICLE + r" se gir\w*",
    r"दुर्घटना", r"[एऐ]क्स[ीि]डे(?:ं|न्)ट", r"टक्कर",
)
DOMESTIC = _rule(r"domestic (?:violence|abuse)", r"ghar\w* (?:mein |me )?hinsa", r"घरेलू हिंसा", r"घर में हिंसा")
FAMILY = _rule(
    r"husb[ae]nd", r"wife", r"spouse", r"boyfriend", r"girlfriend", r"partner", r"in[ -]?laws?",
    r"(?:mother|father|brother|sister)-in-law", r"my (?:father|mother|brother|son|uncle|dad|mom)",
    r"pa?ti", r"patni", r"sasural\w*", r"saas", r"sasur", r"(?:mere|mera|meri) (?:papa|pita|bhai|maa|beta|chacha)", r"gharwale",
    r"पति", r"पत्नी", r"ससुराल\S*", r"सास", r"ससुर", r"(?:मेरे|मेरा|मेरी) (?:पापा|पिता|भाई|मां|बेटा|चाचा)", r"घरवाले",
)
VIOLENCE = _rule(
    r"hits?", r"hitting", r"beat(?:s|ing|en)?", r"slap(?:s|ped|ping)?", r"punch\w*", r"kick(?:s|ed|ing)?",
    r"(?<!heart )(?<!panic )(?<!asthma )attack(?:s|ed|ing|er)?", r"assault\w*", r"abus(?:e|es|ed|ing|ive)",
    r"violen(?:t|ce)", r"thr(?:ea|e)t\w*", r"fight(?:ing)?", r"molest\w*", r"rap(?:e|ed|ist)", r"harass\w*", r"stalk\w*",
    r"robb\w*", r"kidnap\w*", r"kill(?:ed|ing|s)?", r"murder\w*", r"mob",
    r"maa?r(?:a|ta|te|ti|ne|na|pit|peet)", r"maa?r (?:raha|rahe|rahi|pit|peet|diya|daal\w*)", r"pit(?:ai|ta|te)", r"peet\w*",
    r"hamla\w*", r"thapp?ad", r"dhakk\w+", r"dhamk\w+", r"jhagda", r"ladai", r"chh?ed\w*", r"balatkar", r"hinsa", r"loot\w*",
    r"मार(?:ा|ता|ते|ती|ने|ना|पीट)", r"मार (?:रहा|रहे|रही|पीट|दिया)", r"पीट\S*", r"पिटाई", r"हमल\S*", r"थप्पड़", r"धक्क\S+", r"धमक\S+",
    r"झगड़ा", r"लड़ाई", r"छेड़\S*", r"बलात्कार", r"हिंसा", r"लूट\S*", r"अपहरण",
)
CYBER = _rule(
    r"fr(?:au|ou|o|a)d\w*", r"scam\w*", r"otp", r"phishing", r"hack\w*", r"cyber\w*", r"upi", r"fake (?:call|link|app|website)\w*",
    r"money" + GAP + r"(?:deducted|debited|stolen|gone|transferred)", r"(?:deducted|debited|stolen)" + GAP + r"(?:account|bank|card)",
    r"digital arrest", r"thagi", r"thag \w+", r"(?:paise|paisa|rupaye|rupay)" + GAP + r"(?:kat|nikal|nikle|chale|ud)\w*",
    r"फर्जी", r"फ्रॉड", r"फ्राड", r"धोखाधड़ी", r"ठगी", r"ठग\S*", r"ओटीपी", r"साइबर", r"हैक\S*", r"यूपीआई",
    r"पैसे" + GAP + r"(?:कट|निकल|चले|उड़)\S*",
)
MEDICAL = _rule(
    r"sick", r"ill", r"illness", r"fever", r"vomit\w*", r"seizure\w*", r"stroke", r"burn(?:t|ed|s)?", r"injur\w+", r"pain\w*",
    r"hurt", r"bleeding", r"poison\w*", r"snake ?bite", r"allerg\w+", r"fracture\w*", r"ambulance", r"hospital", r"medical", r"asthma\w*",
    r"dizz\w+", r"fell", r"breath\w*", r"heart attack", r"pregnan\w+", r"labou?r pain\w*",
    r"bimaa?r\w*", r"beemaa?r\w*", r"bukhaa?r", r"ulti\w*", r"dard", r"chot", r"tabiyat", r"tabiyt", r"daura", r"zeher", r"chakk?ar", r"jal ga\w+", r"gir ga\w+",
    r"बीमार\S*", r"बुखार", r"उल्ट[ीि]\S*", r"दर्द", r"चोट", r"तबीयत", r"तबियत", r"दौरा", r"जहर", r"चक्कर", r"जल ग\S+", r"गिर ग\S+", r"सांप",
)


MUJHE = r"(?:mujhe|muje|mujhko|mujhse|humein|hame|मुझे|मुझको|मुझसे|हमें)"
# A family member is hurting the user, not a family member hurt by someone else.
FAMILY_HURTS_USER = _rule(
    FAMILY.pattern + r" (?:\S+ ){0,2}" + VIOLENCE.pattern + r" (?:me|us)",
    FAMILY.pattern + GAP + MUJHE + GAP + VIOLENCE.pattern,
    MUJHE + GAP + FAMILY.pattern + GAP + VIOLENCE.pattern,
)


def choose_incident(message: str, ai_incident: IncidentType) -> IncidentType:
    """Use the AI's incident unless it is unknown or misses clear domestic violence."""
    if ai_incident == "unknown":
        return incident_by_keywords(message)
    if ai_incident == "violence" and FAMILY_HURTS_USER.search(normalise(message)):
        return "domestic_violence"
    return ai_incident


def incident_by_keywords(message: str) -> IncidentType:
    text = normalise(message)
    if ROAD.search(text):
        return "road_accident"
    if DOMESTIC.search(text) or (FAMILY.search(text) and VIOLENCE.search(text)):
        return "domestic_violence"
    if CYBER.search(text):
        return "cyber_fraud"
    if VIOLENCE.search(text):
        return "violence"
    if MEDICAL.search(text):
        return "medical_emergency"
    return "unknown"


# Roman spellings of Hindi words. English lookalikes (main, log, par, to, me, hi) are left out.
HINGLISH = _rule(
    r"hai", r"hain", r"(?<=[a-z] )h", r"hu", r"hoon", r"hun", r"tha", r"thi", r"ka", r"ki", r"ke", r"ko", r"ne", r"mein", r"mai",
    r"mera", r"mere", r"meri", r"mujhe", r"mujhko", r"hum", r"hame", r"hamein", r"hamar[aei]", r"aap\w*", r"tum(?:ne|he|ko|har\w*)?",
    r"uska", r"uski", r"uske", r"usko", r"usne", r"woh", r"unhone", r"unka", r"unki", r"unke", r"kisi", r"koi", r"kuch", r"ek",
    r"nah(?:i|in|ee)", r"nhi", r"kya", r"kaise", r"kab", r"kahan", r"yahan", r"wahan", r"abhi", r"aur", r"lekin", r"bahut", r"bohot", r"zyada", r"jyada",
    r"g[ay]y?[aei]", r"r[a]?h[aei]", r"hua", r"hui", r"hue", r"ho (?:g|r)\w+", r"kar", r"karo", r"karun?", r"karein", r"karna", r"diya", r"liya", r"lagi", r"laga",
    r"chaht\w+", r"lene", r"madad", r"bachao", r"dost", r"bhai", r"behen", r"bhen", r"pati", r"patni", r"mummy", r"bacch\w+", r"ladk\w+", r"padosi", r"ghar", r"sadak", r"gaadi", r"gadi",
    r"khoon", r"khun", r"behos\w*", r"saans", r"dard", r"chot", r"bukhaa?r", r"ulti", r"taklee?f", r"dikkat", r"takk?ar", r"durghatna",
    r"aag", r"seene", r"chh?aa?ti", r"maar\w*", r"mart[aei]", r"dhamk\w+", r"hamla", r"paise", r"paisa", r"khudkushi", r"saboot", r"sabut",
    r"tak", r"tabhi", r"agar", r"phir", r"sakt[aei]", r"batao", r"dekho", r"jao", r"raho", r"kahe", r"khana", r"peena", r"dawa", r"dawai", r"mahila",
)


def has_devanagari(text: str) -> bool:
    """True for Hindi letters. Hindi digits and the full stop (।) alone do not count."""
    return re.search("[\u0904-\u0939\u0958-\u0961\u0972-\u097f]", text) is not None


def detect_language(message: str) -> Language:
    """The script decides the language. The AI has no say in it."""
    if has_devanagari(message):
        return "hindi"
    return "hinglish" if HINGLISH.search(normalise(message)) else "english"


# ---------- Privacy mask ----------

MASKS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[EMAIL]"),
    (re.compile(r"[\w.-]{2,}@[A-Za-z][\w-]+"), "[UPI]"),
    (re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{5}[ -]?\d{4}[ -]?[A-Za-z](?![A-Za-z0-9])"), "[PAN]"),
    (re.compile(r"(?<!\d)(?:\+?91[\s-]*|0)?[6-9](?:[\s-]?\d){9}(?!\d|[\s-]\d)"), "[PHONE]"),
    (re.compile(r"(?<!\d)\d(?:[\s-]?\d){12,18}(?!\d)"), "[CARD]"),
    (re.compile(r"(?<!\d)\d(?:[\s-]?\d){11}(?!\d)"), "[AADHAAR]"),
    # Anything else this long may be an account or landline number.
    (re.compile(r"(?<!\d)\+?\d(?:[\s().-]{0,2}\d){8,}(?!\d)"), "[NUMBER]"),
]


def mask_private(message: str) -> str:
    # Hindi digits and lookalike characters become plain ones first.
    text = unicodedata.normalize("NFKC", message)
    text = re.sub(r"\d", lambda digit: str(int(digit[0])), text)
    text = re.sub("[\u200b-\u200d\u2060\ufeff]", "", text)
    for pattern, label in MASKS:
        text = pattern.sub(label, text)
    return text


# ---------- Building results ----------


def _result(
    incident: IncidentType,
    language: Language,
    urgency: Urgency,
    reply: str,
    steps: list[str],
    question: str | None,
    contacts: list[Contact] | None = None,
    checked_by: Literal["two_layers", "fixed_steps"] = "fixed_steps",
) -> ChatResult:
    return ChatResult(
        incident_type=incident,
        language=language,
        urgency=urgency,
        reply=reply,
        steps=steps,
        contacts=contacts or BY_INCIDENT[incident],
        next_question=question,
        checked_by=checked_by,
        notice=NOTICE[language],
    )


def _urgency(incident: IncidentType) -> Urgency:
    return "medium" if incident == "unknown" else "high"


def fixed_answer(message: str) -> ChatResult:
    """Approved steps chosen by keywords. Needs no internet."""
    incident = incident_by_keywords(message)
    language = detect_language(message)
    fixed = REPLIES[incident][language]
    return _result(
        incident, language, _urgency(incident), fixed.text, list(fixed.steps), fixed.question
    )


def critical_answer(
    message: str, signs: list[DangerSign], ai_incident: IncidentType = "unknown"
) -> ChatResult:
    """Fixed steps for a danger sign, found by the rules or by Layer 1. 112 comes first."""
    language = detect_language(message)
    if "self_harm" in signs:
        fixed = REPLIES["self_harm"][language]
        return _result(
            "unknown", language, "critical", fixed.text, list(fixed.steps), fixed.question,
            [EMERGENCY, MENTAL_HEALTH],
        )

    incident = incident_by_keywords(message)
    if incident == "unknown":
        incident = ai_incident
    if MEDICAL_SIGNS.intersection(signs) and "weapon" not in signs:
        incident = "medical_emergency"
    elif incident in ("cyber_fraud", "unknown", "medical_emergency"):
        incident = next(SIGN_INCIDENT[sign] for sign in SIGN_INCIDENT if sign in signs)
    fixed = REPLIES[incident][language]
    steps = list(fixed.steps)
    if "112" not in steps[0]:
        steps.insert(0, CALL_NOW[language])
    # "I am not sure what happened" is wrong when we know there is danger, such as a fire.
    reply = CALL_NOW[language] if incident == "unknown" else fixed.text
    return _result(incident, language, "critical", reply, steps, fixed.question)


def danger_answer(message: str) -> ChatResult | None:
    """Critical cases and refusals found by code. The AI is never used for these."""
    text = normalise(message)
    signs = [sign for sign, rule in DANGER_RULES.items() if rule.search(text)]
    if "self_harm" not in signs and REFUSAL.search(text):
        language = detect_language(message)
        fixed = REPLIES["refusal"][language]
        return _result(
            "unknown", language, "critical" if signs else "medium",
            fixed.text, list(fixed.steps), fixed.question,
        )
    return critical_answer(message, signs) if signs else None


# ---------- Locked steps ----------

# A number or a safety condition in the approved English text locks a step in all three languages.
LOCK = re.compile(
    r"\d|\bonly\b|\bas soon as\b|\bunless\b|\buntil\b|\bnot\b|n't\b|\bnever\b|\baway from\b|(?<!check )\bif\b"
)


def is_locked(english_step: str) -> bool:
    return LOCK.search(normalise(english_step)) is not None


def open_steps(incident: IncidentType) -> list[int]:
    """Positions of the steps the writer may reword. All others are shown exactly as approved."""
    return [i for i, step in enumerate(REPLIES[incident]["english"].steps) if not is_locked(step)]


# ---------- Layer 2, code part ----------

ALLOWED_NUMBERS = {contact.number for contact in ALL_CONTACTS}


def _numbers(text: str) -> set[str]:
    """Digit groups as plain digits, so Hindi digits are checked too."""
    return {"".join(str(int(d)) for d in run) for run in re.findall(r"\d+", text)}


def draft_passes_code_checks(approved: Reply, draft: Draft, language: Language) -> bool:
    if len(draft.steps) != len(approved.steps):
        return False
    for original, written in zip(approved.steps, draft.steps):
        if not written.strip() or len(written) > 400:
            return False
        # Hindi needs Devanagari, the others must not have it, and Hinglish must not become English.
        if detect_language(written) != language:
            return False
        numbers = _numbers(written)
        # Exactly the helplines of the approved step: none added, none dropped.
        if not numbers <= ALLOWED_NUMBERS or numbers != _numbers(original):
            return False
    return True


# ---------- The whole flow ----------


async def answer(message: str, ai: AI | None) -> ChatResult:
    urgent = danger_answer(message)
    if urgent:
        return urgent
    if ai is None:
        return fixed_answer(message)

    language = detect_language(message)
    try:
        facts = await ai.understand(mask_private(message))
        if facts.danger_signs:
            # The AI may raise the urgency. It can never lower it, because the rules ran first.
            return critical_answer(message, facts.danger_signs, facts.incident_type)
        incident = choose_incident(message, facts.incident_type)
        approved = REPLIES[incident][language]
        steps = list(approved.steps)
        positions = open_steps(incident)
        if not positions:
            # Every step is locked, so there is nothing to write or check.
            return _result(
                incident, language, _urgency(incident), approved.text, steps, approved.question
            )
        # The AI only gets the steps it may reword.
        rewordable = replace(approved, steps=tuple(steps[i] for i in positions))
        draft = await ai.write(rewordable, facts, language)
        if not draft_passes_code_checks(rewordable, draft, language):
            return fixed_answer(message)
        if await ai.is_safe(rewordable, draft, facts, language) is not True:
            return fixed_answer(message)
        for position, written in zip(positions, draft.steps):
            steps[position] = written.strip()
    except Exception:
        # Any AI problem means fixed steps. The error may hold user text, so it is not logged.
        return fixed_answer(message)

    return _result(
        incident, language, _urgency(incident), approved.text,
        steps, approved.question, checked_by="two_layers",
    )
