"""Words for feelings. Decided in code, never by the AI. Text must be normalised.

Self-harm phrases are in core.py and are always checked first.
"""

import re
from typing import Literal

from app.text import GAP, rule
from app.who import who_needs_help

_NAHI = r"(?:nahi|nahin|nhi|nahee|nai|na)"
_LONELY = r"(?:feel\w*|fil|mehsoo?s|mahsoo?s|lagta|lagti|lag rah\w+)"

FEELING = rule(
    r"depres\w*", r"dipres\w*", r"sad", r"sadness", r"unhappy", r"miserable", r"hopeless\w*", r"helpless", r"worthless", r"lonely", r"loneliness",
    r"(?:feel\w*|so|all|completely|always|very) (?:\w+ )?alone", r"anxi(?:ous|ety)\w*", r"panic\w*", r"stress(?:ed|ful|ing)?", r"overwhelmed", r"nervous\w*", r"heart ?broken", r"broken inside",
    r"cry", r"cries", r"crying", r"cried", r"mental\w*", r"emotional\w*", r"burn(?:t|ed)? ?out", r"feel\w* (?:so |very )?empty",
    r"(?:feel\w*|been|is|am|i'm) (?:\w+ )?(?:low|down)(?= (?:since|after|lately|these|for|and|because|all)|[.,!?]| ?$)",
    r"feel\w* (?:(?:so|very|really|just|like|a|an|such|completely|totally|quite|bit|always|too) )*(?:failure|loser|useless|hollow|low|down|lost|broken|drained|heavy|guilty|ashamed|unloved|unwanted|homesick|trapped inside)",
    r"(?:numb|dead|empty|hollow|broken|hurting) inside", r"homesick", r"heavy heart", r"heart (?:is|feels) (?:so |very )?heavy", r"grief", r"griev\w+", r"frustrat\w+", r"break ?down", r"no ?(?:one|body) to talk",
    r"(?:very|so|too) tense", r"dimag (?:\w+ )?tense", r"(?:very|so|bahut|bohot|bilkul|ekdum) akel[aei]", r"andar se (?:toot|tut|khaa?li)\w*", r"(?:sab|kuch|sab kuch|kuch bhi) (?:bekaa?r|ac+h+a nahi|feeka)",
    r"बहुत अकेल\S*", r"अंदर से (?:टूट|खाली)\S*", r"(?:सब|कुछ|सब कुछ|कुछ भी) (?:बेकार|अच्छा नहीं)", r"मूड (?:\S+ )?(?:खराब|ऑफ)",
    r"(?:awful|terrible|horrible|bad|low) about (?:myself|my life)", r"(?:can't|cannot|cant) stop (?:worry|think|cry|overthink)\w*", r"overthink\w*", r"ro(?:ti|ta) (?:hoon|hun|hu|hai|hain)", r"रो(?:ती|ता) (?:हूं|है|हैं)",
    r"nothing (?:makes|feels)" + GAP + r"(?:happy|good)", r"(?:not|never|don't|can't)(?: \w+){0,2} happy", r"lost (?:all )?(?:interest|hope)", r"no (?:hope|motivation)",
    r"hate (?:myself|my life)", r"(?:nobody|no one) (?:loves|cares|understands|likes)", r"mood (?:\w+ )?(?:off|kharab|low|swings?)",
    # Hinglish
    r"tension", r"tanaa?v", r"udaa?s\w*", r"dukhi", r"niraa?sh?\w*", r"hataa?sh", r"maa?yoo?s", r"akel[ae]pan", r"akel[aei]" + GAP + _LONELY, _LONELY + GAP + r"akel[aei]",
    r"man+" + GAP + _NAHI + r" (?:lag|kar)\w*", r"(?:man+|dil) (?:\w+ )?(?:bhaa?ri|udaa?s|dukhi)", r"ghab[r]+a\w*", r"bechain\w*",
    r"ron[ae] (?:aa|ka)\w*", r"ro(?:ti|ta|te) (?:reh|rah|hoon|hu)\w*", r"ro rah[aei]", r"(?:toot|tut|tuut)\w*(?: hu[ai])? " + _LONELY, r"dil (?:toot|tut)\w*", r"himmat (?:toot|tut)\w*", r"ma+nsik",
    # Hindi
    r"डिप्रेश\S*", r"अवसाद", r"उदास\S*", r"दुखी", r"निराश\S*", r"हताश", r"मायूस\S*", r"अकेल[ाे]पन", r"अकेल[ाेी]" + GAP + r"(?:महसूस|लग)\S*",
    r"बेचैन\S*", r"घबरा\S*", r"चिंता", r"तनाव", r"टेंशन", r"स्ट्रेस", r"एं[गज]\S*टी", r"पैनिक", r"रोना आ\S*", r"रो(?:ती|ता|ते) रह\S*", r"रो रह\S+",
    r"मन" + GAP + r"नहीं (?:लग|कर)\S*", r"मन (?:\S+ )?(?:भारी|दुखी)", r"दिल टूट\S*", r"मानसिक",
)
# Something is happening that needs its own help. The feeling must not hide it.
_CONCRETE = rule(
    r"missing", r"can(?:'t|not|t) find", r"lost my (?:\w+ )?(?:son|daughter|child|kid|baby|phone|wallet|bag)", r"stole\w*", r"theft", r"robb\w+", r"stalk\w*", r"follow(?:s|ing|ed) (?:me|her|him|us)",
    r"blackmail\w*", r"harass\w*", r"molest\w*", r"rape\w*", r"touch(?:es|ed|ing) me", r"trapped", r"locked", r"baby", r"infant", r"newborn", r"toddler",
    r"(?:car|bike|scooter|scooty|auto|truck|bus|gaa?di)", r"takra\w*", r"(?:कार|बाइक|स्कूटर|गाड़ी|बस|ट्रक)", r"टकरा\S*",
    r"(?:child|kid|bac+h+\w*)" + GAP + r"(?:cry\w*|ro rah\w+|ro raha)",
    r"kho ga\w+", r"gum ho\w*", r"chori", r"chura\w*", r"peecha", r"pichha", r"ched\w*", r"viral", r"navjaat", r"darwa[zj]a tod\w*",
    r"खो ग\S+", r"गुम", r"चोरी", r"पीछा", r"ब्लैकमेल", r"छेड़\S*", r"वायरल", r"नवजात", r"शिशु",
)
# "Mental illness" and "emotional pain" are feelings, not a body problem.
_OF_THE_MIND = rule(r"(?:mental\w*|emotional\w*|ma+nsik) \w+", r"मानसिक \S+", r"burn(?:t|ed)? ?out")
# Here it is enough that it is another person. For injuries, who.py stays more careful.
_PEOPLE = rule(
    r"(?:colleague|classmate|boyfriend|girlfriend|partner|neighbou?r|teacher|boss|student|flatmate|gf|bf)", r"(?:padosan|sahkarmi|student)", r"(?:सहकर्मी|पड़ोसन|टीचर)",
)
# "I don't want to talk to anyone": not a person who needs help.
_NOBODY = rule(r"kisi (?:se|kaam|cheez|bhi)", r"किसी (?:से|काम|चीज|भी)", r"(?:talk|speak) to (?:some|any)(?:one|body)", r"tell some(?:one|body)")
# With a feeling, a cut on the arm may be self-harm.
MAY_BE_SELF_HARM = rule(
    r"(?:cut|cutting|cuts|slit) (?:my |her |his )?(?:\w+ )?(?:arms?|wrists?|legs?|thighs?|skin|veins?)", r"cutting", r"blade", r"(?:haa?th|kalai|nas) (?:kaa?t|kat)\w*", r"(?:हाथ|कलाई|नस) (?:काट|कट)\S*", r"ब्लेड",
)
# A message with one of these words is never small talk, whatever the AI says.
PROBLEM = rule(
    r"feel\w*", r"felt", r"pain\w*", r"hurt\w*", r"ache\w*", r"\w+ache", r"problems?", r"trouble\w*", r"issues?", r"worr\w+", r"scared", r"afraid", r"fear", r"upset", r"angry", r"tired", r"exhausted",
    r"sick", r"ill", r"unwell", r"help me", r"need help", r"emergency", r"danger\w*", r"unsafe", r"can(?:'t|not|t) (?:sleep|eat|cope|focus)", r"not (?:ok|okay|fine|well)", r"lost", r"wrong with me",
    r"dard", r"dukh\w*", r"dar", r"darr", r"pareshaa?n\w*", r"dikkat", r"taklee?f", r"musibat", r"mushkil", r"madad", r"bachao", r"gussa", r"thak\w*", r"bimaa?r", r"mehsoo?s", r"mahsoo?s",
    r"(?:ac+h+a|theek|thik) " + _NAHI, _NAHI + r" (?:ac+h+a|theek|thik)", r"neend " + _NAHI,
    r"दर्द", r"दुख\S*", r"डर\S*", r"परेशान\S*", r"दिक्कत", r"तकलीफ", r"मुसीबत", r"मुश्किल", r"मदद", r"बचाओ", r"गुस्सा", r"थक\S*", r"बीमार", r"महसूस", r"समस्या", r"(?:अच्छा|ठीक) नहीं", r"नींद नहीं",
)


def without_mind_words(text: str) -> str:
    return _OF_THE_MIND.sub(" ", text)


def feeling(text: str) -> Literal["self", "other"] | None:
    """Who has the feeling, or None. If it is not clear, Bob speaks to the user."""
    if not FEELING.search(text) or _CONCRETE.search(text):
        return None
    who = who_needs_help(_PEOPLE.sub("friend", _NOBODY.sub(" ", text)), [("feeling", FEELING)])
    return "other" if who == "other" else "self"
