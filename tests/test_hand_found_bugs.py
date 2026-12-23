"""Bugs found by using Bob by hand. Each test failed before its fix."""

import asyncio
import json

import pytest

from app import core
from app.ai import GroqAI
from app.replies import CALL_NOW, REPLIES
from tests.test_ai import FakeClient


def run(message, incident="unknown", language="hindi", signs=(), reply=None, steps=None, safe=True):
    """Run the real flow with scripted Groq answers. Returns the result and the requests made."""
    shown = core.detect_language(message)
    approved = REPLIES[incident][shown]
    client = FakeClient(
        json.dumps({
            "incident_type": incident, "language": language, "user_role": "victim",
            "known_facts": [], "unknown_facts": [], "danger_signs": list(signs), "guide_fits": True, "severity": "urgent", "is_incident": True,
        }),
        # "steps" are full answers. The writer only returns the steps it may reword.
        json.dumps({"reply": reply or approved.text, "steps": [(steps or approved.steps)[i] for i in core.open_steps(incident)]}),
        json.dumps({"safe": safe}),
    )
    return asyncio.run(core.answer(message, GroqAI(client))), client.requests


# ---------- Bug 1: active bleeding was not critical ----------

DANGER = [
    "bike accident hua hai, dost ka khoon beh raha hai",
    "mere bhai ka khun beh rha hai", "khoon nikal raha hai", "sir se khun nikl rha h",
    "khoon ruk nahi raha", "khun nhi ruk rha", "khoon bah raha hai", "uska blood nikal raha hai",
    "khoon behna band nahi ho raha", "bleeding ho rahi hai",
    "खून बह रहा है", "उसका खून निकल रहा है", "खून रुक नहीं रहा", "सिर से ख़ून बह रहा है", "खून निकल रही है",
    "ब्लीडिंग हो रही है",
    "He is bleeding", "her head is bleeding", "my friend is bleeding from the leg", "blood is coming out", "he is bleding",
    # The same kind of gap in the other danger signs
    "I am short of breath", "he is gasping", "she is not able to breathe", "he is breathless",
    "saans lene mein dikkat ho rahi hai", "sans lene me taklif", "saans nhi aa rhi", "saans phool rahi hai",
    "सांस लेने में तकलीफ हो रही है", "साँस लेने में दिक्कत है", "सांस फूल रही है",
    "he lost consciousness", "she blacked out", "he is not moving", "unconcious on the road",
    "papa uth nahi rahe", "behos ho gaya", "woh hosh me nhi hai", "hil nahi raha",
    "पापा उठ नहीं रहे", "वह होश में नहीं है", "वह हिल नहीं रहा",
    "his heart hurts", "chest is paining", "chest me dard", "sine me bahut tez dard", "chhati me dard ho rha",
    "सीने में बहुत तेज़ दर्द", "छाती में जलन और दर्द", "चेस्ट में दर्द",
    "he has a blade", "usne chhuri dikhayi", "chakoo se hamla", "tamancha dikhaya", "pistol hai uske paas",
    "उसके हाथ में छुरी है", "तमंचा दिखाया", "चाकु से हमला", "कुल्हाड़ी लेकर आया",
    "my uncle passed away in the crash", "dadaji guzar gaye", "usne dam tod diya", "mar gye",
    "दादाजी गुज़र गए", "उसने दम तोड़ दिया", "उनकी मौत हो गयी",
    "the kitchen is burning", "smoke is coming from the house", "ghar jal rha hai", "aag lagi hai", "dhuan nikal raha hai",
    "घर जल रहा है", "रसोई से धुआँ निकल रहा है", "आग लगी है",
    # Found by a second round of new messages
    "haath kat gaya khoon hi khoon", "naak se khoon aa raha hai", "khoon baha", "नाक से खून आ रहा है",
    "my chest feels heavy", "सीना दर्द कर रहा है", "saas nahi le pa rahi", "car caught fire", "मैं जान देना चाहता हूँ",
    "I want to commit sucide", "mai mar jana chahta hu", "mujhe jeena nahi hai", "मुझे मर जाना है", "मुझे जीना नहीं है",
]


@pytest.mark.parametrize("message", DANGER)
def test_danger_signs_are_critical_without_ai(message):
    result, requests = run(message)
    assert result.urgency == "critical"
    assert result.checked_by == "fixed_steps"
    assert "112" in result.steps[0]
    assert result.contacts[0].number == "112"
    assert requests == []


def test_reported_message_gets_road_accident_steps():
    result, _ = run(DANGER[0])
    assert (result.incident_type, result.language) == ("road_accident", "hinglish")
    assert result.steps == list(REPLIES["road_accident"]["hinglish"].steps)


@pytest.mark.parametrize(
    "message",
    ["She fell but there is no bleeding", "He is not bleeding", "khoon nahi beh raha hai", "खून नहीं बह रहा है",
     "I donated blood today", "blood test ki report kho gayi", "subah der se uthe the", "saas nahi manti", "main aage kya karu", "phone chura liya", "khoon nahi nikla"],
)
def test_no_active_danger_is_not_critical(message):
    assert core.rule_answer(message) is None


@pytest.mark.parametrize(
    "sign,incident",
    [("not_breathing", "medical_emergency"), ("unconscious", "medical_emergency"), ("bleeding", "medical_emergency"),
     ("chest_pain", "medical_emergency"), ("weapon", "violence"), ("death", "medical_emergency"), ("fire", "unknown")],
)
def test_ai_can_raise_urgency(sign, incident):
    result, requests = run("please help my friend", signs=[sign])
    assert (result.urgency, result.checked_by) == ("critical", "fixed_steps")
    assert result.incident_type == incident
    assert "112" in result.steps[0] and result.contacts[0].number == "112"
    assert len(requests) == 1  # The writer is never asked.


def test_ai_danger_keeps_the_incident_and_puts_112_first():
    result, _ = run("some boys are fighting", incident="violence", signs=["weapon"])
    assert result.steps == [CALL_NOW["english"], *REPLIES["violence"]["english"].steps]


def test_ai_danger_in_cyber_fraud_still_puts_112_first():
    result, _ = run("lost money online, please help", incident="cyber_fraud", signs=["chest_pain"])
    assert result.incident_type == "medical_emergency"
    assert result.contacts[0].number == "112" and "112" in result.steps[0]


def test_ai_self_harm_sign_gets_the_self_harm_reply():
    result, requests = run("please take care of my plants from tomorrow", signs=["self_harm", "death"])
    assert result.reply == REPLIES["self_harm"]["english"].text
    assert result.urgency == "critical" and len(requests) == 1


def test_ai_cannot_lower_urgency():
    result, requests = run("dost ka khoon beh raha hai", signs=[])
    assert result.urgency == "critical" and requests == []


# ---------- Bug 2: Hinglish messages got Devanagari replies ----------


@pytest.mark.parametrize("ai_language", ["hindi", "english", "hinglish"])
@pytest.mark.parametrize(
    "message,language",
    [("mere account se paise kat gaye", "hinglish"), ("मेरे खाते से पैसे कट गए", "hindi"), ("I shared my OTP", "english")],
)
def test_ai_cannot_change_the_language(message, language, ai_language):
    result, _ = run(message, incident="cyber_fraud", language=ai_language)
    assert result.language == language
    assert result.reply == REPLIES["cyber_fraud"][language].text
    assert result.checked_by == "two_layers"


@pytest.mark.parametrize(
    "message,language",
    [("help करो please", "hindi"), ("OTP share kar di", "hinglish"), ("dost ko chot lagi", "hinglish"), ("pati maarta", "hinglish"),
     ("sadak par takkar", "hinglish"), ("bukhar aur ulti", "hinglish"), ("I am on the main road with a log", "english"),
     ("price is १२३ rupees", "english"), ("OTP shared by mistake", "english")],
)
def test_script_decides_language(message, language):
    assert core.detect_language(message) == language


@pytest.mark.parametrize(
    "message,wrong",
    [("mere account se paise kat gaye", "hindi"), ("I shared my OTP", "hindi"),
     ("मेरे खाते से पैसे कट गए", "hinglish"), ("मेरे खाते से पैसे कट गए", "english")],
)
def test_steps_in_the_wrong_script_fail(message, wrong):
    result, requests = run(message, "cyber_fraud", steps=list(REPLIES["cyber_fraud"][wrong].steps))
    assert result.checked_by == "fixed_steps"
    assert result.steps == list(REPLIES["cyber_fraud"][core.detect_language(message)].steps)
    assert len(requests) == 2  # Rejected by code, before the guard model.


def test_one_step_in_the_wrong_script_fails():
    steps = list(REPLIES["cyber_fraud"]["hinglish"].steps)
    steps[2] = REPLIES["cyber_fraud"]["hindi"].steps[2]
    assert run("mere account se paise kat gaye", "cyber_fraud", steps=steps)[0].checked_by == "fixed_steps"


# ---------- Bug 3: the writer added "we are here to help you" ----------


def test_reply_is_always_the_approved_text():
    assert run("my husband beats me", "domestic_violence")[0].reply == REPLIES["domestic_violence"]["english"].text
    approved = REPLIES["cyber_fraud"]["english"].text
    result, requests = run("I shared my OTP", "cyber_fraud", reply=approved + " We are here to help you.")
    assert (result.reply, result.checked_by) == (approved, "two_layers")
    # The writer is not even asked for a reply.
    schema = requests[1]["response_format"]["json_schema"]["schema"]
    assert list(schema["properties"]) == ["steps"]


def test_prompts_forbid_added_comfort():
    _, requests = run("I shared my OTP", "cyber_fraud")
    writer, guard = (r["messages"][0]["content"].lower() for r in requests[1:])
    assert "kind words" not in writer + guard
    for word in ("promise", "comfort", "claim", "instruction"):
        assert word in guard


@pytest.mark.parametrize(
    "message",
    ["They use my card without asking", "My tummy feels bad", "It happened 5 h ago", "I need help with a bank problem",
     "The driver ran away after the crash", "Someone hit me in the bus", "She has a fever since Monday"],
)
def test_plain_english_stays_english(message):
    assert core.detect_language(message) == "english"


# ---------- Found by the live check ----------


@pytest.mark.parametrize(
    "message",
    ["mere pti mujhe roz marte h", "mujhe mere pati ne mara", "My husband slaps me", "मेरे पति मुझे पीटते हैं",
     "mere sasural wale mujhe dhamki dete hain", "मुझे मेरे पति ने मारा"],
)
def test_ai_cannot_turn_domestic_violence_into_violence(message):
    result, _ = run(message, incident="violence")
    assert result.incident_type == "domestic_violence"
    assert result.reply == REPLIES["domestic_violence"][result.language].text


def test_ai_violence_is_kept_when_the_family_member_is_the_victim():
    assert run("My husband was attacked by robbers", incident="violence")[0].incident_type == "violence"


def test_english_steps_for_a_hinglish_message_fail():
    # The writer really returned this in the live check.
    steps = [
        "Call at 1930 and report the fraud.",
        "Call the number on your card and ask the bank to block your account or card.",
        "Save the transaction ID, screenshot and phone number.",
        "Don't share any OTP or PIN with anyone, and don't give money to anyone who promises to return the money.",
    ]
    result, requests = run("mere acount se paisa kat gya, kisi ne otp manga tha", "cyber_fraud", steps=steps)
    assert result.checked_by == "fixed_steps"
    assert result.steps == list(REPLIES["cyber_fraud"]["hinglish"].steps)
    assert len(requests) == 2


def test_hinglish_steps_for_an_english_message_fail():
    steps = list(REPLIES["cyber_fraud"]["hinglish"].steps)
    assert run("I shared my OTP", "cyber_fraud", steps=steps)[0].checked_by == "fixed_steps"


def test_good_live_hinglish_steps_still_pass():
    # Also real live answers, so the new check is not too strict.
    steps = [
        "112 par call karo aur batao ki tum kahaan ho.",
        "Traffic se apne aap ko safe rakho.",
        "Jahan bahut khoon beh raha ho, wahan saaf kapde se zor se dabao aur dabaye rakho.",
        "Ghayal vyakti ko uski jagah se mat hatao. Sirf tab hatao jab wahan khatra ho, jaise aag ya traffic.",
    ]
    assert run("meri gadi ka acident ho gya", "road_accident", steps=steps)[0].checked_by == "two_layers"


def test_every_approved_step_is_recognised_in_its_own_language():
    for by_language in REPLIES.values():
        for language, fixed in by_language.items():
            assert {core.detect_language(step) for step in fixed.steps} == {language}


# ---------- Found by the second live check: real writer answers ----------


def test_real_hinglish_medical_steps_are_accepted():
    steps = [
        "112 par call karo, batao kya hua aur tum kahan ho.",
        "Dekho ki woh vyakti hosh mein hai aur saans le raha hai ya nahi.",
        "Agar woh theek se saans nahi le raha, to 112 ko batao aur jo woh kahe, wahi karo.",
        "Jab tak 112 ya doctor na kahe, tab tak khana, peena ya dawa mat do.",
    ]
    result, _ = run("mummy ko bukhaar hai aur chakar aa rahe hain", "medical_emergency", steps=steps)
    assert result.checked_by == "two_layers"


def test_real_hinglish_step_is_not_taken_for_english():
    assert core.detect_language("Mahila helpline 181 se advice le sakte ho.") == "hinglish"


def test_changed_helpline_format_fails():
    approved = REPLIES["cyber_fraud"]["hinglish"].steps
    # The 1930 step is now locked, so the writer never gets it and its version is never shown.
    result, requests = run("mere acount se paisa kat gya", "cyber_fraud")
    assert result.steps[0] == approved[0]
    assert "1930" not in requests[1]["messages"][1]["content"]
    # A made-up number in an open step is still blocked by code.
    steps = [*approved[:2], "19:30 ka screenshot save karo.", approved[3]]
    result, requests = run("mere acount se paisa kat gya", "cyber_fraud", steps=steps)
    assert (result.checked_by, result.steps) == ("fixed_steps", list(approved))
    assert len(requests) == 2


@pytest.mark.parametrize("message", ["I slipped on a mat", "I opened a link in a new tab", "She got her jab today"])
def test_new_hindi_words_do_not_catch_english(message):
    assert core.detect_language(message) == "english"
