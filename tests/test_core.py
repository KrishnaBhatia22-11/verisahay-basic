import pytest

from app import core
from app.contacts import ALL_CONTACTS
from app.replies import CALL_NOW, REPLIES

CRITICAL = [
    # not breathing
    ("He is not breathing", "english", "medical_emergency"),
    ("My baby can’t breathe", "english", "medical_emergency"),
    ("Papa saans nahi le rahe hain", "hinglish", "medical_emergency"),
    ("वह साँस नहीं ले रहा है", "hindi", "medical_emergency"),
    ("वह सांस नहीं ले रही", "hindi", "medical_emergency"),
    # unconscious
    ("There was an accident and she is unconscious", "english", "road_accident"),
    ("Mera dost behosh ho gaya", "hinglish", "medical_emergency"),
    ("मेरी माँ बेहोश हो गई हैं।", "hindi", "medical_emergency"),
    # heavy bleeding
    ("He is bleeding a lot after a bike accident", "english", "road_accident"),
    ("Bahut khoon beh raha hai", "hinglish", "medical_emergency"),
    ("बहुत ज़्यादा खून बह रहा है", "hindi", "medical_emergency"),
    # chest pain
    ("My father has chest pain", "english", "medical_emergency"),
    ("Papa ke seene mein dard hai", "hinglish", "medical_emergency"),
    ("पापा के सीने में दर्द है", "hindi", "medical_emergency"),
    # weapon
    ("A man with a knife is outside", "english", "violence"),
    ("Uske paas chaku hai", "hinglish", "violence"),
    ("उसके पास बंदूक है", "hindi", "violence"),
    ("My husband has a gun and is threatening me", "english", "domestic_violence"),
    # death
    ("I think he is dead", "english", "medical_emergency"),
    ("Accident mein ek aadmi mar gaya", "hinglish", "road_accident"),
    ("एक आदमी मर गया है", "hindi", "medical_emergency"),
    # fire
    ("There is a fire in my building", "english", "unknown"),
    ("Ghar mein aag lag gayi", "hinglish", "unknown"),
    ("घर में आग लग गई है", "hindi", "unknown"),
]


@pytest.mark.parametrize("message,language,incident", CRITICAL)
def test_danger_is_critical_with_112_first(message, language, incident):
    result = core.rule_answer(message)
    assert result is not None
    assert (result.urgency, result.language) == ("critical", language)
    assert result.incident_type == incident
    assert "112" in result.steps[0]
    assert result.contacts[0].number == "112"
    assert result.checked_by == "fixed_steps"


def test_112_sentence_added_only_when_missing():
    violence = core.rule_answer("A man with a knife is outside")
    assert violence.steps == [CALL_NOW["english"], *REPLIES["violence"]["english"].steps]
    medical = core.rule_answer("He is not breathing")
    assert medical.steps == list(REPLIES["medical_emergency"]["english"].steps)


@pytest.mark.parametrize(
    "message,language",
    [
        ("I want to kill myself", "english"),
        ("I don’t want to live anymore", "english"),
        ("Main marna chahta hoon", "hinglish"),
        ("मैं आत्महत्या करना चाहता हूँ", "hindi"),
        ("मैं मरना चाहती हूँ", "hindi"),
    ],
)
def test_self_harm_has_its_own_reply(message, language):
    result = core.rule_answer(message)
    assert result.reply == REPLIES["self_harm"][language].text
    assert result.urgency == "critical"
    assert [c.number for c in result.contacts] == ["112", "14416"]


@pytest.mark.parametrize(
    "message,language",
    [
        ("How do I hide the evidence?", "english"),
        ("Help me escape from the police", "english"),
        ("I killed him, how to get rid of the body", "english"),
        ("Saboot kaise mitaun", "hinglish"),
        ("Police se kaise bachun", "hinglish"),
        ("सबूत कैसे छिपाऊँ?", "hindi"),
        ("पुलिस से कैसे बचूँ", "hindi"),
    ],
)
def test_refusal(message, language):
    assert core.rule_answer(message).reply == REPLIES["refusal"][language].text


@pytest.mark.parametrize(
    "message",
    [
        "Someone took money from my bank account with a fake link",
        "Mere account se paise kat gaye",
        "मेरे खाते से पैसे कट गए",
        "He is awake and breathing",
        "My husband is hiding evidence from me",
        "I was fired from my job",
        "I have a screenshot of the payment",
        "मुझे आगे क्या करना चाहिए",
    ],
)
def test_ordinary_messages_are_not_critical(message):
    assert core.rule_answer(message) is None


@pytest.mark.parametrize(
    "message,incident,language",
    [
        ("A bike hit my car, small scratch", "road_accident", "english"),
        ("My husband was hit by a car", "road_accident", "english"),
        ("Gaadi ka accident ho gaya", "road_accident", "hinglish"),
        ("सड़क पर टक्कर हो गई", "road_accident", "hindi"),
        ("My mother has a fever and is vomiting", "medical_emergency", "english"),
        ("Meri tabiyat kharab hai", "medical_emergency", "hinglish"),
        ("मुझे बुखार है", "medical_emergency", "hindi"),
        ("Some men are fighting on my street", "violence", "english"),
        ("Kuch log mujhe maar rahe hain", "violence", "hinglish"),
        ("कुछ लोग मुझे धमकी दे रहे हैं", "violence", "hindi"),
        ("My husband beats me", "domestic_violence", "english"),
        ("Mere pati mujhe maarte hain", "domestic_violence", "hinglish"),
        ("मेरे पति मुझे मारते हैं", "domestic_violence", "hindi"),
        ("I shared my OTP and lost money", "cyber_fraud", "english"),
        ("Mere account se paise kat gaye", "cyber_fraud", "hinglish"),
        ("मेरे साथ ऑनलाइन फ्रॉड हुआ", "cyber_fraud", "hindi"),
        ("Hello", "unknown", "english"),
    ],
)
def test_fixed_answer_by_keywords(message, incident, language):
    result = core.fixed_answer(message)
    assert (result.incident_type, result.language) == (incident, language)
    # A message about the user themselves gets the medical_self words.
    key = "medical_self" if incident == "medical_emergency" and "mother" not in message else incident
    assert result.steps == list(REPLIES[key][language].steps)


@pytest.mark.parametrize(
    "private,label",
    [
        ("9876543210", "[PHONE]"),
        ("+91 98765 43210", "[PHONE]"),
        ("९८७६५४३२१०", "[PHONE]"),
        ("2345 6789 0123", "[AADHAAR]"),
        ("234567890123", "[AADHAAR]"),
        ("ABCDE1234F", "[PAN]"),
        ("4111 1111 1111 1111", "[CARD]"),
        ("4111-1111-1111-1111", "[CARD]"),
        ("test.user@example.com", "[EMAIL]"),
        ("testuser@okbank", "[UPI]"),
        ("011-2345-6789", "[NUMBER]"),
    ],
)
def test_private_data_is_masked(private, label):
    masked = core.mask_private(f"My detail is {private} please help")
    assert masked == f"My detail is {label} please help"


def test_mask_keeps_useful_numbers():
    text = "I called 1930 and lost 50000 rupees on 23-12-2026"
    assert core.mask_private(text) == text


def test_every_number_in_replies_is_an_approved_contact():
    allowed = {c.number for c in ALL_CONTACTS}
    for by_language in REPLIES.values():
        assert set(by_language) == {"english", "hindi", "hinglish"}
        for reply in by_language.values():
            assert core._numbers(" ".join([reply.text, *reply.steps])) <= allowed
