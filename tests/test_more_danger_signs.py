"""Ten more danger signs. All are critical and use the medical emergency reply."""

import asyncio
import json

import pytest

from app import core
from app.ai import GroqAI
from app.replies import REPLIES
from tests.test_ai import FakeClient

SIGNS = {
    "poisoning": ["my son drank phenyl", "she swallowed poison", "he has food poisoning", "usne zeher kha liya", "bacche ne phenyl pi liya",
                  "zahar pi liya", "chuhe marne ki dawa kha li", "उसने ज़हर खा लिया", "बच्चे ने फिनाइल पी लिया", "कीटनाशक पी लिया"],
    "overdose": ["he took an overdose", "she took too many sleeping pills", "over dose of tablets", "usne bahut saari goliyan kha li",
                 "neend ki goliyan kha li", "dawa zyada kha li", "उसने बहुत सारी गोलियाँ खा लीं", "नींद की गोलियां खा ली", "दवा का ओवरडोज़ हो गया"],
    "drowning": ["a boy is drowning", "my friend drowned in the lake", "bachcha nadi mein doob raha hai", "pani me dub gaya",
                 "लड़का नदी में डूब रहा है", "बच्चा पानी में डूब गया"],
    "strangling": ["he is strangling her", "he grabbed my throat", "someone is choking her", "usne mera gala dabaya", "gala ghont raha hai",
                   "उसने मेरा गला दबाया", "वह गला घोंट रहा है"],
    "choking": ["my baby is choking", "food is stuck in his throat", "gale mein khana atak gaya", "gale me sikka fas gaya",
                "गले में खाना अटक गया", "उसके गले में सिक्का फँस गया"],
    "electric_shock": ["he got an electric shock", "she was electrocuted", "got a shock from the wire", "current lag gaya", "bijli ka jhatka laga",
                       "papa ko karant laga", "उसे करंट लग गया", "बिजली का झटका लगा"],
    "stroke": ["I think it is a stroke", "his face is drooping", "her speech is slurred", "papa ko lakwa maar gaya", "brain stroke hua hai", "muh tedha ho gaya",
               "पापा को लकवा मार गया", "उनको स्ट्रोक आया है", "मुँह टेढ़ा हो गया"],
    "snakebite": ["a snake bit him", "snake bite on the leg", "bitten by a snake", "saanp ne kaat liya", "samp ne kata", "saap ne das liya",
                  "साँप ने काट लिया", "सांप ने डस लिया"],
    "seizure": ["he is having a seizure", "she is having fits", "epileptic attack", "mirgi ka daura pada", "use daure pad rahe hain",
                "उसे मिर्गी का दौरा पड़ा", "दौरे पड़ रहे हैं"],
    "no_heartbeat": ["there is no heartbeat", "I can't find a pulse", "his heart stopped", "dhadkan nahi hai", "nabz nahi mil rahi", "dil band ho gaya",
                     "धड़कन नहीं है", "नब्ज़ नहीं मिल रही", "दिल बंद हो गया"],
}
CASES = [(sign, message) for sign, messages in SIGNS.items() for message in messages]


def is_medical(result, message):
    # The same medical guide, in the words for the user, for someone else, or for both. tests/test_who.py checks which one.
    assert result.guide in core.MEDICAL_REPLY.values()
    fixed = REPLIES[result.guide][core.detect_language(message)]
    return (result.incident_type, result.urgency, result.checked_by, result.reply, result.steps, result.contacts[0].number) == (
        "medical_emergency", "critical", "fixed_steps", fixed.text, list(fixed.steps), "112")


@pytest.mark.parametrize("sign,message", CASES)
def test_sign_is_critical_with_the_medical_reply(sign, message):
    assert core.DANGER_RULES[sign].search(core.normalise(message))
    client = FakeClient()
    result = asyncio.run(core.answer(message, GroqAI(client)))
    assert is_medical(result, message)
    assert client.requests == []


@pytest.mark.parametrize("sign", SIGNS)
def test_layer_1_can_report_the_sign(sign):
    client = FakeClient(json.dumps({"incident_type": "violence", "danger_signs": [sign], "guide_fits": True, "severity": "urgent", "is_incident": True, "user_role": "witness", "known_facts": [], "unknown_facts": []}))
    result = asyncio.run(core.answer("please help my friend", GroqAI(client)))
    assert is_medical(result, "please help my friend")
    schema = client.requests[0]["response_format"]["json_schema"]["schema"]
    assert sign in schema["properties"]["danger_signs"]["items"]["enum"]


@pytest.mark.parametrize("message", ["My husband is strangling me", "accident ke baad daure pad rahe hain", "मेरे पति ने मेरा गला दबाया"])
def test_medical_reply_is_used_even_with_another_incident(message):
    assert is_medical(core.rule_answer(message), message)


def test_a_weapon_still_gets_the_get_safe_steps():
    result = core.rule_answer("a man with a knife is strangling her")
    assert result.incident_type == "violence" and "112" in result.steps[0]


@pytest.mark.parametrize("message", ["I took an overdose because I want to die", "main phansi laga lunga", "I will hang myself", "मैं फाँसी लगा लूँगा"])
def test_self_harm_still_comes_first(message):
    assert core.rule_answer(message).reply == REPLIES["self_harm"][core.detect_language(message)].text


@pytest.mark.parametrize("message", [
    "mere paise doob gaye online scheme mein", "मेरे पैसे डूब गए", "bijli ka bill fraud", "gala kharab hai", "sir dard ki goli chahiye",
    "I got a shock when I saw the bank message", "मेरा गला खराब है", "sample bill aaya hai",
])
def test_ordinary_messages_stay_ordinary(message):
    assert core.rule_answer(message) is None
