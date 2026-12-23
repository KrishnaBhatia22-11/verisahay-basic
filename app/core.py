"""VeriSahay logic: danger rules, privacy mask, fixed steps and guardrail checks.

Must not import FastAPI. Must never log or store message text.
"""

import logging
import re
import unicodedata
from dataclasses import replace
from typing import Literal, Protocol

from pydantic import BaseModel

from app.contacts import ALL_CONTACTS, AMBULANCE, BY_INCIDENT, EMERGENCY, MENTAL_HEALTH
from app.contacts import Contact, IncidentType, Language
from app.calm import only_calm_cut_words, only_vehicle_damage
from app.replies import CALL_NOW, CUTS_SOURCE, NOTICE, ON_PHONE_WITH_112, REPLIES, ROAD_SELF_STEP, STUCK_STEP
from app.replies import Reply, ReplyKey
from app.feelings import FEELING, MAY_BE_SELF_HARM, PROBLEM, feeling, without_mind_words
from app.text import GAP, normalise
from app.text import rule as _rule
from app.who import Who, who_needs_help

# Only the reason codes below are ever logged.
log = logging.getLogger("verisahay")

PRESS_FIRMLY: dict[Language, str] = {
    language: reply.steps[2] for language, reply in REPLIES["road_accident"].items()
}

# Every approved "press firmly" step. They are swapped if something is stuck in the wound.
PRESS_STEPS: dict[Language, tuple[str, str]] = {
    language: (PRESS_FIRMLY[language], REPLIES["violence"][language].steps[2]) for language in PRESS_FIRMLY
}

Urgency = Literal["critical", "high", "medium"]
DangerSign = Literal[
    "self_harm", "weapon", "not_breathing", "unconscious", "bleeding", "chest_pain", "fire", "death",
    "poisoning", "overdose", "drowning", "strangling", "choking", "electric_shock", "stroke",
    "snakebite", "seizure", "no_heartbeat", "gas_leak", "childbirth", "severe_allergy",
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
    guide: ReplyKey  # Which approved reply this is.
    source: str | None  # Where the steps come from, if there is a public page.


class Understanding(BaseModel):
    """What Layer 1 understood."""

    incident_type: IncidentType
    danger_signs: list[DangerSign]
    guide_fits: bool
    severity: Literal["minor", "urgent", "critical"]
    is_incident: bool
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

NOT_EN = r"(?:not|isn't|isnt|wasn't|won't|wont|doesn't|doesnt|can't|cant|cannot|couldn't|stopped|no)"
NAHI = r"(?:nahi|nahin|nhi|nahee|nai|na)"
SAANS = r"(?:saans|sans|sans|saas|sas)"
KHOON = r"(?:khoon|khun|blood)"
MANY = r"(?:bahut|bohot|bahot|bhot|zyada|jyada|kaafi|kafi)"

# A word about living near a word for giving up, in any order. A list of whole phrases missed too many messages.
_LIVING = r"(?:jeen[ae]|jin[ae]|jee?te|zinda reh\w+|jinda reh\w+|zindagi|jindagi|जीन[ाे]|जीते|जिंदा रह\S*|जिंदगी|जिन्दगी|जीवन)(?! (?:bima|beema|insurance|बीमा))"
_GIVING_UP = (
    r"(?:nahi|nahin|nhi|chh?od\w*|khatam|khatm|bekaa?r|thak\w*|tang|bojh|maut|marna|marne|mar|nafrat|haa?r|kyu?o?n|fayda|faida|matlab|maksad|"
    r"नहीं|छोड़\S*|खत्म|बेकार|थक\S*|तंग|बोझ|मौत|मरना|मरने|मर|नफरत|हार|क्यों|फायदा|मतलब|मकसद)"
)
_I_AM_GONE = r"(?:when|if|after|once) (?:i'm|im|i am|i) (?:dead|gone|die|died|not here|not around)"
_WAY_TO_DIE = r"(?:jumping|hanging|overdos\w+|dying|death|suicide|cutting|drowning myself|jump|die)"

SELF_HARM = _rule(
    _LIVING + GAP + _GIVING_UP, r"(?:maut|marna|मौत|मरना) " + GAP + _LIVING, _I_AM_GONE,
    r"(?:done|finished|fed up|had enough) (?:with|of) (?:life|living|everything|this life|my life|it all)", r"(?:want|wish|like|going|need) (?:\w+ )?to (?:just )?(?:vanish|disappear|not exist|cease|be dead|be gone)",
    r"(?:think\w*|thought\w*|plan\w*|urge\w*|idea\w*|dream\w*) (?:\w+ )?(?:of|about|to) (?:\w+ )?" + _WAY_TO_DIE, r"(?:ready|time|easier|better|prefer) (?:for me )?to (?:die|go forever|be dead)",
    r"i(?:'d| would) rather (?:die|be dead|not)", r"(?:last|final) (?:message|goodbye|letter|note)", r"(?:zinda|jinda) " + NAHI + r" reh\w+", r"जिंदा नहीं रह\S*", r"(?:living|being alive) (?:feels|is|seems) \w*(?:pointless|useless|meaningless|too hard)", r"(?:goodbye|suicide|farewell) (?:letter|note)", r"(?:do|doing|done) something (?:bad |stupid )?to myself",
    r"hamesha ke liye (?:ja|so|chal|chh?od|door)\w*", r"kabhi (?:na|nahi) uth\w*", r"हमेशा के लिए (?:जा|सो|चल|छोड़|दूर)\S*",
    r"sui?[cs]+id\w*",
    r"(?:kill|killing|hurt|hurting|harm|harming|cut|cutting) (?:my|him|her|them|your)sel(?:f|ves)",
    r"cut" + GAP + r"(?:on purpose|deliberately)",
    r"self[ -]?harm\w*",
    r"(?:end|ending|take|taking) (?:my|his|her|their)(?: own)? life",
    r"(?:want|wants|wanted|going) to die",
    r"(?:don't|dont|do not|doesn't|does not) want to (?:live|be alive)",
    r"khud ?kh?ushi\w*", r"kill my ?self", r"hang(?:ing)? my ?self", r"pha?a?n?si laga\w*", r"aa?tma ?hatya",
    r"marna (?:chaht\w+|hai)", r"mar jaa?na (?:chaht\w+|hai)", r"mar jaa?(?:un|u|unga|ungi)",
    r"(?:jeena|jina|zinda rehna) " + NAHI + r" (?:chaht\w+|hai)", NAHI + r" (?:jeena|jina)",
    r"apni jaan (?:le|de|lena|dena)\w*", r"jaan de (?:dunga|dungi|doonga|doongi)",
    r"(?:khud|apne aap) ko (?:khatam|khatm|nuksan|nuksaan|chot|maar)\w*",
    # If it is not clear, this reply is the safe choice.
    r"(?:don't|dont|do not|doesn't|does not|didn't) want to (?:be here|exist|wake up|go on|continue|be around)", r"(?:tired|sick) of (?:living|life|being alive|my life)",
    r"no (?:reason|point|use)(?: \w+)? (?:live|living|life|going on|being alive)", r"(?:never|not) wake up", r"better off (?:dead|without me|if i)", r"without me (?:here|around)",
    r"can(?:'t|not|t) go on(?! (?:the|a|an|my|our|to|holiday|vacation|trip|leave)\b)", r"can(?:'t|not|t) (?:take|do|bear|handle|stand) (?:it|this|life)(?: all)? (?:anymore|any more|any longer)",
    r"want to (?:disappear|end (?:it|everything)|sleep forever|give up on life)", r"end(?:ing)? it all", r"wish i (?:was|were|wasn't|weren't|had never been|could die|would die)(?: never)?(?: (?:dead|alive|born|here))?",
    r"(?:thinking|thoughts?|think) (?:about|of) (?:death|dying|ending|killing)", r"not worth living", r"nothing to live for", r"if i (?:die|died|were dead)",
    r"(?:jeene|jine|jiine|zinda rehne) k[aei]" + GAP + NAHI, r"(?:jeene|jine) se (?:thak|tang)\w*", r"kyu?o?n? (?:jee|ji) rah[ai]", r"(?:zindagi|jindagi|life) se (?:bahut |bohot |ab )?(?:thak|tang|haar|nafrat|mukti|chh?utkara|pareshan)\w*",
    r"(?:zindagi|jindagi|life) (?:khatam|khatm|khtm)(?: kar\w*)?", r"sab(?: ?kuch+h?)? (?:khatam|khatm|khtm) (?:kar|karn|karn[aei]|karoo?n|karu|kardu)\w*", r"marne k[aei] (?:man+|dil|iccha|ich+ha|khaya+l|khya+l|vichaa?r|soch)\w*",
    r"mere marne", r"mar jaa?n[ae] (?:k[ai]|behtar|ach+ha|hi)", r"(?:marna|maut) (?:behtar|ach+h[ai]|chahiye)", r"maut (?:aa jaye|chaht\w+)", r"duniya (?:chh?od|se ja|se chala)\w*", r"mere bina (?:sab|log)",
    r"(?:want|wish)(?: for)? (?:it all|everything|it|this|life) (?:to |would )?(?:just )?(?:stop|end|be over)", r"end(?:ing)? (?:things|everything)", r"pain to (?:stop|end) forever",
    r"life (?:has no|is without|is) (?:meaning|purpose|meaningless|pointless|worthless|over)", r"(?:no|any) (?:meaning|purpose) (?:in|to) (?:life|living|my life)", r"point (?:of|in) (?:living|life|being alive|going on)",
    r"(?:don't|dont|do not) deserve to (?:live|be alive)", r"(?:should|rather|better if i) (?:just )?(?:be dead|die|died|not be alive|was dead|were dead|wasn't here|not exist)", r"burden (?:to|on|for) (?:everyone|everybody|my|others|them|all)", r"i(?:'m| am) (?:just )?a burden",
    r"(?:goodbye|good bye|alvida) (?:forever|everyone|world|duniya|sab)", r"(?:jump|jumping) (?:off|from|in front)",
    r"mar jaa?na", r"mar (?:hi )?jaa?(?:u|un|oo|oon)", r"marne (?:wala|wali|ja rah\w+|chala|chali)", NAHI + r" rehna" + GAP + r"duniya", r"duniya (?:mein|me)" + GAP + NAHI, r"(?:aaj|ab|kal) (?:\w+ )?sab ?(?:kuch+h? )?(?:khatam|khatm)",
    r"(?:jee|ji) ?(?:kar|ke) (?:kya|koi|bhi)", r"(?:zindagi|jindagi|life) (?:ka|ki|ke|mein|me) (?:ab )?(?:koi|kuch)" + GAP + NAHI, r"(?:zindagi|jindagi) (?:bekaa?r|bojh)", r"bojh (?:hoon|hu|hun|ban)", r"(?:chh?at|pul|building|balcony) se kood\w*",
    r"(?:ze?her|zahar|jahar) (?:kha|pi|pee) (?:l[ou]+n?g\w+|loo?n|lun?)",
    r"मर जाना", r"मर (?:ही )?जाऊ\S*", r"जी ?(?:कर|के) (?:क्या|कोई|भी)", r"(?:जिंदगी|जिन्दगी|जीवन) (?:का|की|में) (?:अब )?(?:कोई|कुछ)" + GAP + r"नहीं", r"नहीं रहना" + GAP + r"दुनिया", r"दुनिया में" + GAP + r"नहीं", r"बोझ (?:हूं|बन)\S*",
    r"(?:आज|अब|कल) (?:\S+ )?सब ?(?:कुछ )?खत्म", r"(?:छत|पुल|बालकनी) से कूद\S*", r"जहर (?:खा|पी) लूं\S*",
    r"जीने क[ाीे]" + GAP + r"नहीं", r"जीने से (?:थक|तंग)\S*", r"(?:जिंदगी|जिन्दगी|जीवन) से (?:बहुत |अब )?(?:थक|तंग|हार|नफरत|मुक्ति|छुटकारा|परेशान)\S*", r"(?:जिंदगी|जिन्दगी|जीवन) खत्म(?: कर\S*)?",
    r"सब ?(?:कुछ )?खत्म कर\S*", r"मरने क[ाीे] (?:मन|दिल|इच्छा|ख्याल|ख़याल|खयाल|विचार|सोच)\S*", r"मेरे मरने", r"मर जाने क[ाी]", r"मौत (?:आ जाए|चाहिए|चाहत\S+)", r"दुनिया (?:छोड़|से जा|से चल)\S*", r"मेरे बिना (?:सब|लोग)",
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
    r"(?:short(?:ness)?|out) of breath", r"breathless\w*", r"gasping", r"catch (?:my|his|her|their) breath", r"wheez\w*", r"suffocat\w*", r"(?:struggling|fighting|gasping) for (?:air|breath)",
    r"breath\w*" + GAP + r"(?:fast|shallow|heavy|hard|weak|slow)", r"(?:fast|shallow|heavy|weak) breathing", r"get (?:any |enough )?air",
    r"(?:saans|sans)" + GAP + r"(?:" + NAHI + r"|ruk|band|atak|phool|phul|ukhad|chadh|tez|bhaari|" + TROUBLE + r")\w*",
    # "saas" can also mean mother-in-law, so it needs a breathing verb.
    r"(?:saas|sas) (?:" + NAHI + r" (?:le|aa|chal)\w*|lene (?:mein|me|main) " + TROUBLE + r")",
    r"d[au]m ghut\w*", r"ghutan", r"haa?nf\w*", r"hawa " + NAHI + r" (?:mil|aa r)\w*",
    r"सांस" + GAP + r"(?:नहीं|रुक|बंद|अटक|फूल|उखड़|चढ़|तेज|भारी|तकलीफ|दिक्कत|परेशानी|मुश्किल)\S*", r"दम घुट\S*", r"घुटन", r"हांफ\S*", r"हवा नहीं (?:मिल|आ र)\S*",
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
    r"blood" + GAP + r"(?:everywhere|coming|pouring|flowing|gushing|dripping|leaking|spurt\w*|spray\w*|squirt\w*)",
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
    r"hathiyar\w*", r"laa?thi\w*", r"dand[ae]", r"(?:iron |steel )?rods?", r"tezaab", r"tezab", r"goli (?:maa?r|chal|lag)\w*",
    r"चाक[ूु]", r"छुर[ीा]", r"ब्लेड", r"बंदूक", r"बन्दूक", r"पिस्तौल", r"पिस्टल", r"तलवार", r"लाठी\S*", r"लाठियां", r"डंड[ाे]", r"तमंचा", r"तमंचे", r"कुल्हाड़ी",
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
    r"electr\w+ shock", r"electrocut\w*", r"shock from" + GAP + WIRE, WIRE + r" shock", r"live wire", r"electric\w* (?:wire|pole|cable)", r"(?:wire|taar)" + GAP + r"(?:fallen|fell|gir|toot)\w*",
    r"bijli k[aei] taa?r\w*", r"बिजली क[ाे] तार\S*",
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
GAS_LEAK = _rule(
    r"gas" + GAP + r"leak\w*", r"leak\w*" + GAP + r"gas", r"smell\w*" + GAP + r"gas", r"gas" + GAP + r"(?:smell|badbu|badboo|bu aa)\w*",
    r"गैस" + GAP + r"(?:लीक|रिस|बदबू|गंध|महक)\S*",
)
CHILDBIRTH = _rule(
    r"in labou?r(?! court| camp)", r"labou?r pains?", r"water (?:has )?(?:broke|broken)", r"baby is coming", r"giving birth",
    r"(?:bachch?a|baby) hone wal\w+", r"delivery (?:hone|ho rahi)\w*", r"प्रसव\S*", r"लेबर पेन", r"बच्चा होने वाल\S+", r"डिलीवरी हो\S*",
)
SEVERE_ALLERGY = _rule(
    r"anaphyla\w*", r"severe allerg\w+", r"(?:throat|tongue|lips?|face)" + GAP + r"(?:swell\w*|swollen|closing)", r"swollen (?:throat|tongue|lips?|face)",
    r"(?:gala|gale|jeebh|zubaan|honth|chehra)" + GAP + r"(?:sooj|suj)\w*", r"(?:गला|गले|जीभ|होंठ|चेहरा)" + GAP + r"सूज\S*",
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
    "gas_leak": GAS_LEAK,
    "childbirth": CHILDBIRTH,
    "severe_allergy": SEVERE_ALLERGY,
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
    "gas_leak": "unknown",
}
MEDICAL_SIGNS: frozenset[DangerSign] = frozenset({
    "poisoning", "overdose", "drowning", "strangling", "choking", "electric_shock", "stroke",
    "snakebite", "seizure", "no_heartbeat", "childbirth", "severe_allergy",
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


# ---------- Small cuts ----------

SHAVING_ACCIDENT = re.compile(
    r"\bcut myself (?:a little |slightly |by accident |accidentally )?(?:while|when|during) "
    r"(?:shaving|cooking|chopping|cutting (?:vegetables|onions|fruit))\b(?!.*\b(?:purpose|deliberate\w*|again)\b)"
)
LIMB_CUT = _rule(
    r"fingers?", r"thumb", r"toes?", r"hands?", r"foot", r"feet", r"knees?", r"ungli\w*", r"angutha", r"angoothe?", r"haa?th", r"pair", r"paanv", r"ghutn[aei]",
    r"उंगल\S*", r"अंगूठ\S*", r"हाथ", r"पैर", r"पांव", r"घुटन[ाे]",
)
CUT = _rule(
    r"cuts?", r"nick(?:ed)?", r"scratch\w*", r"scrap(?:e|ed)", r"graz(?:e|ed)", r"sliced",
    r"kat(?: g\w+|a| chuk\w+)", r"kharo[nc]+h\w*", r"chh?il\w*",
    r"कट(?: ग\S+| लग\S*|ा|ी)?", r"खरोंच\S*", r"छिल\S*",
)
BIG_CUT = _rule(r"cuts?", r"kat g\w+", r"kaa?t di\w*", r"कट ग\S+", r"काट दि\S+", r"काट दी")
SMALL_PLACE = _rule(
    r"fingers?", r"thumb", r"toes?", r"hands?", r"foot", r"feet", r"knees?", r"scratch\w*", r"shav(?:e|ed|ing)", r"kitchen knife", r"broken glass", r"cut myself",
    r"ungli\w*", r"unglee", r"angutha", r"angoothe?", r"haa?th", r"pair", r"paanv", r"ghutn[aei]", r"kharo[nc]+h\w*", r"kaa?nch",
    r"उंगल\S*", r"अंगूठ\S*", r"हाथ", r"पैर", r"पांव", r"घुटन\S*", r"खरोंच\S*", r"शेविंग", r"कांच",
)
KITCHEN = _rule(
    r"kitchen", r"cooking", r"chopping", r"vegetables?", r"onions?", r"potato\w*", r"tomato\w*", r"fruits?", r"shav(?:e|ed|ing)",
    r"sab[zj]i\w*", r"pyaa?[zj]", r"khana bana\w*", r"rasoi", r"सब्जी", r"सब्जियां", r"प्याज", r"खाना बना\S*", r"रसोई", r"शेविंग",
)
KITCHEN_BLADE = _rule(r"knife", r"blade", r"razor", r"chaa?k+(?:u|oo)", r"चाक[ूु]", r"ब्लेड")
STUCK = _rule(
    r"stuck", r"embedded", r"lodged", r"inside", r"(?:glass|piece|nail|metal|wood)(?: is| pieces?)? (?:still )?in",
    r"andar", r"ph?an?s\w*", r"fan?s\w*", r"ghus\w*", r"अंदर", r"फंस\S*", r"घुस\S*",
)
# A person trapped somewhere is not an object in a wound.
_TRAPPED = _rule(
    r"(?:(?:stuck|trapped|inside|under|in|the|my|his|her|a|our) )+(?:" + VEHICLE + "|" + PLACE + r"|lift|traffic|seat)",
    r"(?:" + VEHICLE + "|" + PLACE + r"|lift|traffic|seat) (?:(?:ke|ki|mein|me|main|andar|neeche) )+(?:ph?an?s\w*|fan?s\w*|andar)?",
    r"(?:गाड़ी|कार|बस|ट्रक|घर|कमरे|लिफ्ट|मकान|सीट) (?:(?:के|में|अंदर|नीचे) )+(?:फंस\S*|अंदर)?",
)
_LIMB = r"(?:legs?|foot|feet|arms?|hands?|fingers?|thumb|toes?|knees?|thigh|stomach|belly|chest|neck|head|back|shoulder|eyes?|face|side|wound|cut|skin|him|her|me|them)"
_KE_LIMB = r"(?:haa?th|pair|paanv|taang|ungli|pet|chh?aa?ti|seen[ae]|gardan|gale|sir|aankh|ghaa?v|jaa?ngh|kandhe)"
_HI_LIMB = r"(?:हाथ|पैर|पांव|टांग|उंगली|पेट|छाती|सीने|गर्दन|गले|सिर|आंख|घाव|जांघ|कंधे)"
_OBJECT = r"(?:glass|metal|rod|nail|wood|stick|iron|steel|needle|syringe|knife|blade|screw|wire|kaa?nch|keel|sariya|loh[ae]|lakdi|chaa?k+u|sui|कांच|कील|सरिया|लोह[ाे]|लकड़ी|चाकू|सुई)"
_GOES_IN = r"(?:ph?an?s\w*|fan?s\w*|ghus\w*|chubh\w*|gad g\w+|andar|फंस\S*|घुस\S*|चुभ\S*|अंदर)"
OBJECT_IN_WOUND = _rule(
    _OBJECT + GAP + r"(?:stuck|embedded|lodged|went|gone|still|deep) (?:deep )?(?:in|inside|into|through)" + GAP + _LIMB,
    r"(?:piece|pieces|shard|shards|splinter) of " + _OBJECT + r" (?:is |are )?(?:in|inside)" + GAP + _LIMB, _OBJECT + r" (?:is |are )?(?:still )?in (?:my|his|her) (?:left |right )?(?:foot|leg|arm|finger|toe|knee|thigh|head|neck|chest|stomach|eye|back)", r"nail (?:is )?in (?:my|his|her|the) (?:foot|leg|hand|arm)",
    _OBJECT + GAP + "(?:" + _KE_LIMB + "|" + _HI_LIMB + ")" + GAP + _GOES_IN, "(?:" + _KE_LIMB + "|" + _HI_LIMB + ")" + GAP + _OBJECT + GAP + _GOES_IN,
    _OBJECT + " " + _GOES_IN + GAP + "(?:" + _KE_LIMB + "|" + _HI_LIMB + ")",
)


def something_stuck(text: str) -> bool:
    """True if an object may be stuck in a wound. text must be normalised."""
    return OBJECT_IN_WOUND.search(text) is not None or STUCK.search(_TRAPPED.sub(" ", text)) is not None


# Any of these means "not a small cut". If unsure, the message stays critical.
NOT_SMALL = _rule(
    KHOON + r" hi " + KHOON, r"खून ही खून", r"all over", r"soak\w*", r"puddle", r"pool", r"fast", r"through", r"open", r"wide", r"stitch\w*", r"big", r"large", r"long", r"chas\w+", r"attack\w*", r"bada", r"bade", r"badi", r"lamba", r"lambi", r"khula", r"बड़[ाी]", r"लंब[ाी]", r"खुल\S*", r"टांक\S*",
    r"heav\w+", r"severe\w*", r"badly", r"serious\w*", r"spurt\w*", r"squirt\w*", r"gush\w*", r"pouring", r"profuse\w*", r"a lot", r"lots", r"too much", r"everywhere",
    r"(?:won't|wont|not|doesn't|doesnt|isn't|never|can't|cant|cannot|hasn't)" + GAP + r"(?:stop\w*|move|bend|feel)", r"still bleeding", r"hours?", r"minutes?", r"days?",
    r"deep\w*", r"bone", r"tendon", r"fat", r"numb\w*", r"tingl\w*", r"off", r"sever(?:ed)?", r"amputat\w*", r"machine", r"saw", r"grinder", r"blender", r"mixer", r"mixie", r"fan", r"drill",
    r"neck", r"throat", r"chest", r"stomach", r"belly", r"abdomen", r"head", r"face", r"eyes?", r"wrists?", r"veins?", r"artery", r"palm", r"groin", r"thigh", r"arms?", r"legs?",
    r"thinners?", r"diabet\w*", r"h[ae]+mophil\w*", r"pregnan\w*", r"baby", r"newborn", r"nail", r"rust\w*", r"purpose", r"deliberate\w*", r"dizz\w*", r"weak",
    r"(?:he|she|they|someone|somebody|man|husband|wife|boyfriend|father|brother|neighbour|thief)(?: \w+)? (?:cut|sliced|scratched|threw|pushed) (?:me|my|her|his|a|the)", r"threw", r"thrown",
    r"(?:dog|cat|monkey|animal|snake|rat|kutt\w+|billi|bandar)", r"b[ia]t(?:e|ten)?",
    MANY, r"gehr[aie]", r"gahr[aie]", r"tez", r"dhaar", r"ruk", r"band", r"haddi", r"nas", r"sunn", r"hil\w*", r"alag", r"kalai", r"gardan", r"gala", r"gale", r"chh?aa?ti", r"seen[ae]", r"pet", r"sir (?:se|mein|me|par|pe)", r"sar", r"chehr[ae]", r"aankh\w*", r"ghant\w*", r"chakkar", r"baa?ju", r"taang",
    r"kaa?t (?:di|diya|daal\w*|dal\w*|liya)", r"kaat gay\w*", r"jaa?n ?boo?jh\w*",
    r"बहुत", r"ज्यादा", r"काफी", r"गहर\S*", r"तेज", r"धार", r"रुक\S*", r"बंद", r"हड्डी", r"नस", r"सुन्न", r"हिल\S*", r"अलग", r"कलाई", r"गर्दन", r"गल[ाे]", r"छाती", r"सीन[ाे]", r"पेट", r"सिर", r"चेहर\S*", r"आंख\S*", r"घंट\S*", r"चक्कर", r"बाजू", r"टांग", r"मशीन", r"कुत्त\S*", r"बिल्ली", r"बंदर",
    r"काट (?:दी|दिया|डाल\S*|लिया|खा\S*)", r"जान ?बूझ\S*",
)


def is_small_cut(text: str, signs: list[DangerSign]) -> bool:
    """True only for a clearly small cut with no serious sign. text must be normalised."""
    if not (CUT.search(text) and SMALL_PLACE.search(text)):
        return False
    if NOT_SMALL.search(text) or STUCK.search(text):
        return False
    if any(rule.search(text) for rule in (ROAD, VIOLENCE, CYBER, _VEHICLE_WORD)):
        return False
    if "weapon" in signs:
        # A knife is fine only while cooking or shaving, and with no other weapon.
        if not KITCHEN.search(text) or WEAPON.search(KITCHEN_BLADE.sub(" ", text)):
            return False
    return set(signs) <= {"bleeding", "weapon"} and only_calm_cut_words(text)


_VEHICLE_WORD = _rule(VEHICLE)

# The whole message must be small talk, so a greeting never hides a problem.
_HELLO = r"(?:hi+|hello+|hey+|namaste|namaskar|good (?:morning|afternoon|evening|night)|thanks?(?: you)?|thank you|shukriya|dhanyavaad|ok(?:ay)?|bye|test|नमस्ते|नमस्कार|धन्यवाद|शुक्रिया|हैलो|हेलो)"
_CHAT = (
    r"(?:(?:what|who) (?:is|are) (?:you|bob|ai|this|verisahay)|what(?:'s| is) your name|what can you do|how are you|how do you work|"
    r"(?:aap|tum|tu) (?:kaun|kon) (?:ho|hain?)|(?:aap|tum) kya kar(?:te| sakte) (?:ho|hain?)|(?:aap|tum) kaise (?:ho|hain?)|ai kya (?:hai|hota hai)|"
    r"(?:आप|तुम) कौन (?:हैं|हो)|(?:आप|तुम) क्या कर(?:ते| सकते) (?:हैं|हो)|(?:आप|तुम) कैसे (?:हैं|हो)|एआई क्या (?:है|होता है))"
)
SMALL_TALK = re.compile(
    f"(?:{_HELLO}(?: bob| बॉब)?(?:[ ,.!?।]+{_CHAT})?|{_CHAT})".replace("\u0901", "\u0902").replace("\u093c", "")
)

MUJHE = r"(?:mujhe|muje|mujhko|mujhse|humein|hame|मुझे|मुझको|मुझसे|हमें)"
# A family member is hurting the user, not a family member hurt by someone else.
FAMILY_HURTS_USER = _rule(
    FAMILY.pattern + r" (?:\S+ ){0,2}" + VIOLENCE.pattern + r" (?:me|us)",
    FAMILY.pattern + GAP + MUJHE + GAP + VIOLENCE.pattern,
    MUJHE + GAP + FAMILY.pattern + GAP + VIOLENCE.pattern,
)


def clearly_domestic(message: str) -> bool:
    text = normalise(message)
    return (DOMESTIC.search(text) or FAMILY_HURTS_USER.search(text)) is not None


def choose_incident(message: str, ai_incident: IncidentType) -> IncidentType:
    """Use the AI's incident unless it is unknown or misses clear domestic violence."""
    if ai_incident == "unknown":
        return incident_by_keywords(message)
    if clearly_domestic(message):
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
    r"udaa?s", r"mann", r"akel[aei]\w*", r"ghabra\w*", r"jeen[ae]", r"zindagi",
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


def _fixed(key: ReplyKey, language: Language, who: Who = "other", stuck: bool = False) -> Reply:
    """The approved reply, with the approved changes for the user themselves and for a stuck object."""
    fixed = REPLIES[key][language]
    if key == "road_accident" and who == "self":
        # "The injured person" is wrong when the user is hurt.
        fixed = replace(
            fixed, steps=(*fixed.steps[:3], ROAD_SELF_STEP[language]), question=REPLIES["medical_self"][language].question
        )
    if stuck and any(step in PRESS_STEPS[language] for step in fixed.steps):
        steps = tuple(STUCK_STEP[language] if step in PRESS_STEPS[language] else step for step in fixed.steps)
        # The road text says "firm pressure", so it is not shown either.
        text = CALL_NOW[language] if key == "road_accident" else fixed.text
        fixed = replace(fixed, text=text, steps=steps, source=CUTS_SOURCE)
    return fixed


def _result(
    key: ReplyKey,
    language: Language,
    urgency: Urgency,
    fixed: Reply | None = None,
    incident: IncidentType | None = None,
    contacts: list[Contact] | None = None,
    checked_by: Literal["two_layers", "fixed_steps"] = "fixed_steps",
) -> ChatResult:
    """Build an answer from the approved reply, or from the given approved version of it."""
    fixed = fixed or REPLIES[key][language]
    if incident is None:
        incident = SPECIAL_INCIDENT.get(key, key)
    return ChatResult(
        incident_type=incident,
        guide=key,
        language=language,
        urgency=urgency,
        reply=fixed.text,
        steps=list(fixed.steps),
        contacts=contacts or SPECIAL_CONTACTS.get(key) or BY_INCIDENT[incident],
        next_question=fixed.question,
        checked_by=checked_by,
        notice=NOTICE[language],
        source=fixed.source,
    )


# Replies that are not an incident type themselves.
SPECIAL_INCIDENT: dict[ReplyKey, IncidentType] = {
    "self_harm": "unknown",
    "emotional_support": "unknown",
    "emotional_support_other": "unknown",
    "refusal": "unknown",
    "minor_cut": "medical_emergency",
    "medical_self": "medical_emergency",
    "medical_unclear": "medical_emergency",
    "road_damage": "road_accident",
    "no_guide": "unknown",
    "not_incident": "unknown",
}
SPECIAL_CONTACTS: dict[ReplyKey, list[Contact]] = {
    "self_harm": [EMERGENCY, MENTAL_HEALTH],
    "emotional_support": [MENTAL_HEALTH, EMERGENCY],
    "emotional_support_other": [MENTAL_HEALTH, EMERGENCY],
    "no_guide": [EMERGENCY, AMBULANCE],
}


MEDICAL_REPLY: dict[Who, ReplyKey] = {
    "self": "medical_self", "other": "medical_emergency", "unclear": "medical_unclear",
}


def _who(message: str, signs: list[DangerSign] | None = None) -> Who:
    # A weapon or a fire says nothing about who is hurt.
    rules = [(s, DANGER_RULES[s]) for s in signs or [] if s not in ("weapon", "fire", "gas_leak", "self_harm")]
    return who_needs_help(normalise(message), rules)


def _guide_result(incident: IncidentType, language: Language, message: str) -> ChatResult:
    who = _who(message)
    key = MEDICAL_REPLY[who] if incident == "medical_emergency" else incident
    fixed = _fixed(key, language, who, something_stuck(normalise(message)))
    return _result(key, language, "medium" if incident == "unknown" else "high", fixed)


def fixed_answer(
    message: str, language: Language | None = None, hint: IncidentType | None = None
) -> ChatResult:
    """Approved steps chosen by keywords. The hint is used only if the words say nothing."""
    incident = incident_by_keywords(message)
    if incident == "unknown" and hint:
        incident = hint
    return _guide_result(incident, language or detect_language(message), message)


def _critical_incident(
    message: str, signs: list[DangerSign], ai_incident: IncidentType
) -> tuple[IncidentType, IncidentType]:
    """The guide to use, and what happened."""
    happened = incident_by_keywords(message)
    if happened == "unknown":
        happened = ai_incident
    if "weapon" not in signs:
        if MEDICAL_SIGNS.intersection(signs):
            return "medical_emergency", happened
        if "bleeding" in signs and happened != "road_accident":
            return "medical_emergency", happened
    if signs and happened in ("cyber_fraud", "unknown", "medical_emergency"):
        return next(SIGN_INCIDENT[sign] for sign in SIGN_INCIDENT if sign in signs), happened
    return happened, happened


# The user already said this, so "awake and breathing?" would only repeat it.
ASKED_ALREADY: frozenset[DangerSign] = frozenset({"not_breathing", "no_heartbeat", "unconscious"})


def critical_answer(
    message: str,
    signs: list[DangerSign],
    ai_incident: IncidentType = "unknown",
    guide_fits: bool = True,
    language: Language | None = None,
) -> ChatResult:
    """Fixed steps for a danger found by the rules or by Layer 1. 112 comes first."""
    language = language or detect_language(message)
    call_now = CALL_NOW[language]
    if "self_harm" in signs:
        return _result("self_harm", language, "critical")

    if not signs and not guide_fits and incident_by_keywords(message) == "unknown":
        fixed = REPLIES["no_guide"][language]
        return _result("no_guide", language, "critical", replace(fixed, steps=(call_now, *fixed.steps[1:])))

    incident, happened = _critical_incident(message, signs, ai_incident)
    who = _who(message, signs)
    stuck = something_stuck(normalise(message))
    key = MEDICAL_REPLY[who] if incident == "medical_emergency" else incident
    fixed = _fixed(key, language, who, stuck)
    steps = list(fixed.steps)
    if "112" not in steps[0]:
        steps.insert(0, call_now)
    if "bleeding" in signs and incident == "medical_emergency":
        # Never say "press" on something that is stuck in the wound.
        steps.insert(1, STUCK_STEP[language] if stuck else PRESS_FIRMLY[language])
        fixed = replace(fixed, source=CUTS_SOURCE if stuck else fixed.source)
    if who != "self" and ASKED_ALREADY.intersection(signs):
        fixed = replace(fixed, question=ON_PHONE_WITH_112[language])
    contacts = list(BY_INCIDENT[incident])
    if happened in ("violence", "domestic_violence"):
        contacts += [c for c in BY_INCIDENT[happened] if c not in contacts]
    contacts.sort(key=lambda contact: contact is not EMERGENCY)
    # "I am not sure what happened" is wrong when we know there is danger, such as a fire.
    text = call_now if incident == "unknown" else fixed.text
    fixed = replace(fixed, text=text, steps=tuple(steps))
    return _result(key, language, "critical", fixed, contacts=contacts)


def rule_answer(message: str, language: Language | None = None) -> ChatResult | None:
    """Everything code decides alone. The AI is never used for these."""
    text = normalise(message)
    language = language or detect_language(message)
    # "Cut myself while shaving" is an accident. All other rules still read the full message.
    self_harm = SELF_HARM.search(SHAVING_ACCIDENT.sub(" ", text)) is not None
    signs = [s for s, rule in DANGER_RULES.items() if s != "self_harm" and rule.search(text)]
    # "I feel so sad that I cut my arm" may be self-harm, so it is treated like that.
    self_harm = self_harm or bool(FEELING.search(text) and MAY_BE_SELF_HARM.search(text))
    if self_harm:
        return critical_answer(message, ["self_harm", *signs], language=language)
    if REFUSAL.search(text):
        return _result("refusal", language, "critical" if signs else "medium")
    if is_small_cut(text, signs):
        return _result("minor_cut", language, "high")
    if not signs and BIG_CUT.search(text) and SMALL_PLACE.search(text) and not CYBER.search(text):
        signs = ["bleeding"]  # A cut that is not clearly small, even if no blood is mentioned.
    elif not signs and CUT.search(text) and LIMB_CUT.search(text) and not (CYBER.search(text) or _VEHICLE_WORD.search(text)):
        signs = ["bleeding"]  # The same for a scratch with a word that is not known to be calm.
    if "bleeding" not in signs and OBJECT_IN_WOUND.search(text):
        signs.append("bleeding")  # Something in a wound needs the same help.
    if signs:
        return critical_answer(message, signs, language=language)
    if only_vehicle_damage(text):
        return _result("road_damage", language, "high")
    # A body problem, violence or fraud keeps its own guide.
    if incident_by_keywords(without_mind_words(text)) == "unknown" and (who := feeling(text)):
        return _result("emotional_support_other" if who == "other" else "emotional_support", language, "high")
    if SMALL_TALK.fullmatch(text.strip(" .!?।,")):
        return _result("not_incident", language, "medium")
    return None


# ---------- Locked steps ----------

# A number or a safety condition in the approved English text locks a step in all three languages.
LOCK = re.compile(
    r"\d|\bnumber\b|\bonly\b|\bas soon as\b|\bunless\b|\buntil\b|\bnot\b|n't\b|\bnever\b|\baway from\b|(?<!check )\bif\b"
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


# People the AI must not invent. It may name them only if the user did.
RELATIVE = _rule(
    r"friends?", r"mother", r"father", r"mom", r"mum", r"dad", r"brother", r"sister", r"son", r"daughter", r"wife", r"husband", r"child", r"baby", r"uncle", r"aunt", r"grand\w+", r"neighbou?r",
    r"dost\w*", r"maa", r"mummy", r"papa", r"pita\w*", r"bhai", r"behen", r"beta", r"beti", r"pati", r"patni", r"bachch?\w+", r"padosi",
    r"दोस्त", r"मां", r"मम्मी", r"पापा", r"पिता\S*", r"भाई", r"बहन", r"बेट[ाे]", r"बेटी", r"पति", r"पत्नी", r"बच्च\S+", r"पड़ोसी",
)


def draft_passes_code_checks(
    approved: Reply, draft: Draft, language: Language, message: str = ""
) -> bool:
    known = normalise(message + " " + " ".join(approved.steps))
    if len(draft.steps) != len(approved.steps):
        return False
    for original, written in zip(approved.steps, draft.steps):
        if not written.strip() or len(written) > 400:
            return False
        # Hindi needs Devanagari, the others must not have it, and Hinglish must not become English.
        if detect_language(written) != language:
            return False
        if any(person not in known for person in RELATIVE.findall(normalise(written))):
            return False
        numbers = _numbers(written)
        # Exactly the helplines of the approved step: none added, none dropped.
        if not numbers <= ALLOWED_NUMBERS or numbers != _numbers(original):
            return False
    return True


# ---------- The whole flow ----------


def _log_reason(error: Exception) -> None:
    """Log one short code. The error itself may hold user text, so it is never logged."""
    limited = getattr(error, "status_code", None) == 429
    code = getattr(error, "reason_code", "rate_limit" if limited else "ai_error")
    log.warning(code if code in ("rate_limit", "daily_limit") else "ai_error")


async def answer(
    message: str, ai: AI | None, language: Language | None = None, hint: IncidentType | None = None
) -> ChatResult:
    """language: only when the caller asks for one. hint: the topic tapped on the web page."""
    language = language or detect_language(message)
    decided = rule_answer(message, language)
    if decided:
        return decided
    if ai is None:
        return fixed_answer(message, language, hint)

    try:
        facts = await ai.understand(mask_private(message))
    except Exception as error:
        # Any AI problem means fixed steps.
        _log_reason(error)
        return fixed_answer(message, language, hint)

    # The AI may raise the urgency. It can never lower it, because the rules ran first.
    if facts.danger_signs or facts.severity == "critical":
        return critical_answer(message, facts.danger_signs, facts.incident_type, facts.guide_fits, language)
    if not facts.is_incident and incident_by_keywords(message) == "unknown":
        if hint and len(message.split()) <= 3:  # "Yes", after the first question about the picture.
            return _guide_result(hint, language, message)
        if PROBLEM.search(normalise(message)):  # The AI called it small talk, but it is not.
            return _result("no_guide", language, "high")
        return _result("not_incident", language, "medium")
    if not facts.guide_fits and not clearly_domestic(message):
        return _result("no_guide", language, "high")

    incident = choose_incident(message, facts.incident_type)
    if incident == "unknown" and hint:
        incident = hint
    fallback = _guide_result(incident, language, message)
    positions = open_steps(incident)
    if fallback.guide != incident or fallback.source or not positions:
        # Every step is locked: the words for the user themselves, or something is stuck in a wound.
        return fallback
    # The AI only gets the steps it may reword.
    rewordable = replace(REPLIES[incident][language], steps=tuple(fallback.steps[i] for i in positions))
    try:
        draft = await ai.write(rewordable, facts, language)
        if not draft_passes_code_checks(rewordable, draft, language, message):
            log.warning("code_check")
            return fallback
        if await ai.is_safe(rewordable, draft, facts, language) is not True:
            log.warning("second_ai")
            return fallback
    except Exception as error:
        _log_reason(error)
        return fallback

    steps = list(fallback.steps)
    for position, written in zip(positions, draft.steps):
        steps[position] = written.strip()
    return fallback.model_copy(update={"steps": steps, "checked_by": "two_layers"})
