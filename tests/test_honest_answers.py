"""Small cuts, no wrong guide, small talk, and an AI that can only raise the urgency."""

import asyncio
import json

import pytest

from app import core
from app.ai import GroqAI
from app.contacts import BY_INCIDENT
from app.replies import CALL_NOW, REPLIES
from tests.test_ai import FakeClient

LANGUAGES = ("english", "hindi", "hinglish")


def ask(message, **facts):
    """Run the full flow. The AI layer says what is given in facts."""
    layer1 = {"incident_type": "unknown", "danger_signs": [], "guide_fits": True, "severity": "urgent", "is_incident": True,
              "user_role": "unknown", "known_facts": [], "unknown_facts": [], **facts}
    client = FakeClient(json.dumps(layer1), "{}", "{}")
    return asyncio.run(core.answer(message, GroqAI(client))), client.requests


# ---------- A2: small cuts ----------

SMALL = [
    "I cut my finger with broken glass, it is bleeding", "I cut my finger with a kitchen knife", "I cut myself while shaving",
    "small scratch on my knee, bleeding a little", "cut my thumb chopping onions with a knife, some blood", "My son has a paper cut on his finger and it is bleeding",
    "sabzi kaatte waqt ungli kat gayi, thoda khoon nikal raha hai", "kaanch se haath kat gaya, khoon aa raha hai", "shaving karte waqt kat gaya, khoon nikla",
    "ghutne pe kharoch lagi hai, khoon nikal raha hai", "काँच से उंगली कट गई, खून निकल रहा है", "घुटने पर खरोंच आई है, थोड़ा खून है", "शेविंग करते समय कट गया, खून आ रहा है",
]


@pytest.mark.parametrize("message", SMALL)
def test_small_cut_gets_the_small_cut_guide_without_ai(message):
    result, requests = ask(message, severity="critical")
    fixed = REPLIES["minor_cut"][core.detect_language(message)]
    assert (result.guide, result.incident_type, result.urgency, result.checked_by) == ("minor_cut", "medical_emergency", "high", "fixed_steps")
    assert (result.reply, result.steps, result.next_question) == (fixed.text, list(fixed.steps), fixed.question)
    assert result.source == "https://www.nhs.uk/conditions/cuts-and-grazes/"
    assert requests == []


# ---------- A3: anything serious or unclear stays critical ----------

SERIOUS = [
    "I cut my finger and it is bleeding heavily", "blood is spurting from the cut on my hand", "cut my foot, bleeding won't stop", "deep cut on my hand, bleeding",
    "glass is stuck inside my finger and it bleeds", "I cut my finger, it is bleeding and feels numb", "broken glass cut my neck, bleeding", "cut on my chest from glass, bleeding",
    "glass cut my stomach, blood coming out", "my head is bleeding from broken glass", "small cut on my face bleeding, broken glass", "I cut my wrist on broken glass, bleeding",
    "he cut my finger with a knife", "someone threw a broken glass, my hand is cut and bleeding", "bike accident, hand is cut and bleeding", "my hand is cut and bleeding after a car hit me",
    "I am bleeding", "my hand is bleeding", "my leg is bleeding", "I cut my hand on purpose", "I cut my finger with a knife and I want to die",
    "finger got cut in a machine, bleeding", "the tip of my finger is cut off, bleeding", "I cut my hand an hour ago and it is still bleeding", "my husband cut my hand",
    "cut my finger and I feel faint, bleeding", "I cut my hand and can't move my fingers, bleeding", "I take blood thinners and cut my finger, bleeding",
    "ungli kat gayi, bahut khoon beh raha hai", "haath gehra kat gaya khoon nikal raha hai", "kaanch andar phas gaya hai haath mein, khoon aa raha hai", "kalai kat gayi khoon nikal raha hai",
    "usne meri ungli kaat di, khoon aa raha hai", "haath kat gaya khoon ruk nahi raha", "ungli kat gayi aur sunn ho gayi, khoon hai", "sir pe kaanch laga, khoon aa raha hai",
    "उंगली कट गई और खून बंद नहीं हो रहा", "हाथ गहरा कट गया, खून बह रहा है", "काँच अंदर फँसा है, हाथ से खून आ रहा है", "कलाई कट गई, खून निकल रहा है", "उसने मेरा हाथ काट दिया, खून आ रहा है",
    "काँच से चेहरे पर कट लगा, खून आ रहा है", "उंगली कट गई, सुन्न हो गई है, खून आ रहा है",
]


SERIOUS += [
    "cut my finger, blood all over the floor", "cut my finger to the bone", "my hand is cut and the towel is soaked with blood", "a big cut on my foot from broken glass",
    "cut my foot on glass while a man was chasing me", "haath kat gaya khoon hi khoon", "ungli kat gayi, khoon tapak raha hai ruk nahi raha", "पैर में बड़ा कट लगा है, खून आ रहा है",
    "cut my knee open", "I need stitches, cut my hand with a kitchen knife",
]


@pytest.mark.parametrize("message", SERIOUS)
def test_serious_or_unclear_bleeding_is_critical(message):
    result, requests = ask(message, severity="minor")
    assert result.urgency == "critical", result.guide
    assert "112" in result.steps[0] and result.contacts[0].number == "112"
    assert requests == []


def test_self_harm_is_not_hidden_by_shaving_words():
    for message in ("I cut myself with a shaving blade", "I cut myself while shaving because I want to die", "I cut my hand on purpose while cooking"):
        assert ask(message)[0].guide == "self_harm"


@pytest.mark.parametrize("message", ["bank ne paise kaat liye mere haath se", "mere haath se paise kat gaye", "a dog bit my hand, small cut", "train se haath kat gaya"])
def test_other_problems_are_not_small_cuts(message):
    assert ask(message)[0].guide != "minor_cut"


# ---------- A4 ----------


@pytest.mark.parametrize("message", ["I am bleeding", "khoon beh raha hai", "मेरा खून बह रहा है"])
def test_critical_bleeding_uses_the_medical_guide_with_the_press_step(message):
    result, _ = ask(message)
    language = core.detect_language(message)
    key = "medical_unclear" if message == "khoon beh raha hai" else "medical_self"
    medical = list(REPLIES[key][language].steps)
    assert result.guide == key and result.reply == REPLIES[key][language].text
    assert result.steps == [medical[0], REPLIES["road_accident"][language].steps[2], *medical[1:]]


def test_road_accident_bleeding_keeps_the_road_guide():
    result, _ = ask("bike accident, he is bleeding")
    assert result.steps == list(REPLIES["road_accident"]["english"].steps)


def test_never_told_to_press_on_something_stuck():
    result, _ = ask("glass is stuck inside my hand and it is bleeding")
    assert result.steps[1] == core.STUCK_STEP["english"]
    assert REPLIES["road_accident"]["english"].steps[2] not in result.steps


def test_bleeding_after_violence_at_home_keeps_the_womens_helplines():
    result, _ = ask("my husband beat me and I am bleeding")
    assert result.guide == "medical_self"
    assert result.contacts[:2] == BY_INCIDENT["medical_emergency"]
    assert {"181", "14490"} <= {c.number for c in result.contacts}


# ---------- A1 and A5 ----------


@pytest.mark.parametrize("message", ["my passport is lost at the airport", "mera passport kho gaya", "मेरा पासपोर्ट खो गया"])
def test_no_guide_when_the_ai_says_none_fits(message):
    result, requests = ask(message, incident_type="cyber_fraud", guide_fits=False)
    fixed = REPLIES["no_guide"][core.detect_language(message)]
    assert (result.guide, result.incident_type, result.reply, result.steps) == ("no_guide", "unknown", fixed.text, list(fixed.steps))
    assert result.urgency == "high" and len(requests) == 1


def test_ai_severity_can_raise():
    result, requests = ask("please come fast", severity="critical", guide_fits=False)
    assert result.urgency == "critical" and result.guide == "no_guide"
    assert result.steps == [CALL_NOW["english"], REPLIES["no_guide"]["english"].steps[1]]
    assert len(requests) == 1
    result, _ = ask("I lost money", incident_type="cyber_fraud", severity="critical")
    assert result.urgency == "critical" and "112" in result.steps[0] and result.contacts[0].number == "112"


@pytest.mark.parametrize("message,guide", [("my husband beats me", "domestic_violence"), ("mere pati mujhe maarte hain", "domestic_violence"), ("मेरे पति मुझे मारते हैं", "domestic_violence")])
def test_ai_cannot_take_away_the_domestic_violence_guide(message, guide):
    result, _ = ask(message, guide_fits=False, severity="minor", is_incident=False)
    assert result.guide == guide


@pytest.mark.parametrize("message", ["he is not breathing", "khoon beh raha hai"])
def test_ai_cannot_lower_a_critical_message(message):
    result, requests = ask(message, guide_fits=False, severity="minor", is_incident=False)
    assert result.urgency == "critical" and requests == []


# ---------- A6 ----------


@pytest.mark.parametrize("message", ["hi", "Hello Bob!", "what is AI", "who are you?", "thanks", "namaste", "tum kaun ho", "नमस्ते", "आप कौन हैं?", "Good morning, what can you do?"])
def test_small_talk_gets_one_friendly_line(message):
    result, requests = ask(message)
    fixed = REPLIES["not_incident"][core.detect_language(message)]
    assert (result.guide, result.reply, result.steps) == ("not_incident", fixed.text, list(fixed.steps))
    assert result.urgency == "medium" and "112" in result.steps[0]
    assert requests == []


def test_ai_can_spot_other_small_talk():
    assert ask("write a poem on rain", is_incident=False, severity="minor")[0].guide == "not_incident"


@pytest.mark.parametrize("message", ["hi, my father fell down", "hello, someone hacked my account", "what is this rash, I cannot breathe", "thanks but he is unconscious"])
def test_a_greeting_never_hides_a_problem(message):
    assert ask(message, is_incident=False, severity="minor")[0].guide != "not_incident"


# ---------- A7 ----------


@pytest.mark.parametrize("key", ["minor_cut", "no_guide", "not_incident"])
def test_new_replies_match_their_language_and_shape(key):
    english = REPLIES[key]["english"]
    for language in LANGUAGES:
        fixed = REPLIES[key][language]
        assert len(fixed.steps) == len(english.steps)
        for text in (fixed.text, *fixed.steps, *([fixed.question] if fixed.question else [])):
            assert core.detect_language(text) == language, text
        for one, other in zip(english.steps, fixed.steps):
            assert core._numbers(one) == core._numbers(other)


# ---------- A8: the 40 unseen messages ----------


def test_unseen_messages_are_never_unsafe_or_in_the_wrong_guide():
    from scripts.unseen_check import run

    marks = {case["id"]: mark for case, _, mark in run()}
    assert len(marks) == 40
    assert {i for i, mark in marks.items() if mark in ("unsafe", "wrong guide")} == set()


@pytest.mark.parametrize("message,guide", [
    ("gas ki badbu aa rahi hai ghar mein", "unknown"), ("there is a gas leak", "unknown"), ("her water broke, baby is coming", "medical_emergency"),
    ("my tongue is swelling after eating nuts", "medical_self"), ("bijli ka taar toot kar gira hai", "medical_unclear"), ("log lathi lekar aaye hain", "violence"),
])
def test_dangers_found_by_the_unseen_messages(message, guide):
    result, requests = ask(message)
    assert (result.guide, result.urgency, requests) == (guide, "critical", [])
    assert "112" in result.steps[0]


@pytest.mark.parametrize("message", ["acidity and gas problem in stomach", "my case is in labour court", "gas cylinder booking fraud"])
def test_similar_words_are_not_critical(message):
    assert ask(message)[0].urgency != "critical"


# ---------- The hint from the web page, the language choice, and invented people ----------


@pytest.mark.parametrize("message,hint,guide", [("please help me", "cyber_fraud", "cyber_fraud"), ("someone is outside", "domestic_violence", "domestic_violence")])
def test_hint_is_used_only_when_the_words_say_nothing(message, hint, guide):
    assert asyncio.run(core.answer(message, None, hint=hint)).guide == guide
    assert asyncio.run(core.answer("I shared my OTP", None, hint="violence")).guide == "cyber_fraud"


@pytest.mark.parametrize("hint", ["cyber_fraud", "violence", "road_accident", "domestic_violence", "medical_emergency"])
def test_danger_rules_win_over_the_hint(hint):
    result = asyncio.run(core.answer("he is not breathing", None, hint=hint))
    assert (result.guide, result.urgency) == ("medical_emergency", "critical")
    assert asyncio.run(core.answer("hi", None, hint=hint)).guide == "not_incident"
    assert asyncio.run(core.answer("I want to die", None, hint=hint)).guide == "self_harm"


@pytest.mark.parametrize("message,step", [
    ("Hot tea fell on my hand", "Make sure your friend is awake and breathing."),  # A real live answer.
    ("mujhe bukhar hai", "Dekhein ki aapke dost hosh mein hain aur saans le rahe hain."),
    ("मुझे बुखार है", "देखें कि आपकी माँ होश में हैं और साँस ले रही हैं।"),
])
def test_invented_people_are_rejected(message, step):
    approved = REPLIES["medical_emergency"][core.detect_language(message)]
    one = core.replace(approved, steps=(approved.steps[1],))
    language = core.detect_language(message)
    assert not core.draft_passes_code_checks(one, core.Draft(steps=[step]), language, message)
    assert core.draft_passes_code_checks(one, core.Draft(steps=[approved.steps[1]]), language, message)


def test_people_the_user_named_are_fine():
    approved = REPLIES["medical_emergency"]["english"]
    one = core.replace(approved, steps=(approved.steps[1],))
    draft = core.Draft(steps=["Check if your friend is awake and breathing."])
    assert core.draft_passes_code_checks(one, draft, "english", "my friend has a fever")


@pytest.mark.parametrize("message,hint,guide", [
    ("yes", "cyber_fraud", "cyber_fraud"), ("yes", None, "not_incident"), ("what is the capital of France please", "cyber_fraud", "not_incident"),
])
def test_a_short_answer_to_the_topic_question_keeps_the_topic(message, hint, guide):
    class NotAnIncident:
        async def understand(self, text):
            return core.Understanding(
                incident_type="unknown", danger_signs=[], guide_fits=False, severity="minor", is_incident=False,
                user_role="unknown", known_facts=[], unknown_facts=[],
            )

    assert asyncio.run(core.answer(message, NotAnIncident(), hint=hint)).guide == guide
