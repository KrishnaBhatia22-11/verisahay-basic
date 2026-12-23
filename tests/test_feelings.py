"""Emotional support: fixed, no AI, 14416 first. Self-harm and every danger sign always win."""

import json
import re
from pathlib import Path

import pytest

from app import core
from app.contacts import EMERGENCY, MENTAL_HEALTH
from app.replies import REPLIES
from tests.test_final_polish import ask

ROOT = Path(__file__).resolve().parent.parent
SELF = [
    "Mere ko depression ho raha hai", "I feel depressed", "bahut akela feel ho raha hai", "mann nahi lagta", "ghabrahat ho rahi hai", "मैं बहुत उदास हूँ", "मुझे डिप्रेशन है",
    "I feel so sad", "I feel hopeless", "I am lonely", "I am very anxious", "I am panicking", "I am under a lot of stress", "bahut tension hai", "main bahut udaas hoon", "मुझे बहुत घबराहट हो रही है", "बहुत तनाव है",
]
OTHER = ["mera dost depression mein hai", "my friend is depressed", "my mother feels very lonely", "mujhe lagta hai mera bhai depression mein hai", "मेरा दोस्त डिप्रेशन में है", "my colleague is very depressed"]
SELF_HARM = [
    "jeene ka mann nahi hai", "sab khatam karna hai", "I don't want to be here anymore", "जीने का मन नहीं है", "mujhe depression hai aur main marna chahta hoon", "I feel sad and I want to die",
    "I am tired of living", "zindagi se tang aa gaya hoon", "मैं ज़िंदगी से थक गया हूँ", "I feel so sad that I cut my arm", "I can't take it anymore", "I wish I was never born", "mujhe marne ka khayal aata hai",
]


def check(result, requests, key):
    fixed = REPLIES[key][result.language]
    assert (result.guide, result.incident_type, result.urgency, result.checked_by) == (key, "unknown", "high", "fixed_steps")
    assert (result.reply, result.steps, result.next_question) == (fixed.text, list(fixed.steps), None)
    assert result.contacts == [MENTAL_HEALTH, EMERGENCY] and requests == []


@pytest.mark.parametrize("message", SELF)
def test_feelings_get_support_without_ai(message):
    check(*ask(message, is_incident=False), "emotional_support")


@pytest.mark.parametrize("message", OTHER)
def test_someone_else_gets_helping_words(message):
    check(*ask(message, is_incident=False), "emotional_support_other")


@pytest.mark.parametrize("message", SELF_HARM)
def test_self_harm_always_wins(message):
    result, requests = ask(message, is_incident=False)
    assert (result.guide, result.urgency) == ("self_harm", "critical") and requests == []


@pytest.mark.parametrize("message", [
    "I feel anxious and I have chest pain", "ghabrahat ho rahi hai aur saans nahi aa rahi", "I am panicking, I can't breathe", "मुझे घबराहट है और सीने में दर्द है", "I am depressed and took too many pills",
    "I am stressed, there is a fire in my house", "bahut tension hai, papa behosh hai",
])
def test_every_danger_sign_wins(message):
    result, _ = ask(message, is_incident=False)
    assert result.urgency == "critical" and "112" in result.steps[0]


@pytest.mark.parametrize("message,guide", [
    ("my husband beats me and I feel depressed", "domestic_violence"), ("I lost money in an online scam and I am so stressed", "cyber_fraud"), ("I am panicking, my daughter is missing", "no_guide"),
    ("ek aadmi mera peecha kar raha hai, bahut ghabrahat ho rahi hai", "no_guide"), ("my baby is crying and will not feed", "no_guide"),
])
def test_a_concrete_problem_is_not_hidden_by_a_feeling(message, guide):
    kind = guide if guide != "no_guide" else "unknown"
    assert ask(message, incident_type=kind, guide_fits=guide != "no_guide")[0].guide == guide


@pytest.mark.parametrize("message", [
    "I feel weird today", "mera pet dard kar raha hai", "I am scared", "mujhe dar lag raha hai", "I have a problem", "mujhe ek problem hai", "main bahut pareshan hoon", "I am worried about tomorrow",
    "मुझे डर लग रहा है", "मैं परेशान हूँ", "I need help", "meri madad karo", "I am so tired", "mujhe accha nahi lag raha",
])
def test_never_small_talk_when_there_is_a_feeling_pain_or_problem(message):
    assert ask(message, is_incident=False, guide_fits=False)[0].guide != "not_incident"
    assert ask(message, is_incident=False, guide_fits=True)[0].guide != "not_incident"


def test_real_small_talk_is_still_small_talk():
    for message in ("hi", "who are you?", "write a poem on rain", "नमस्ते"):
        assert ask(message, is_incident=False)[0].guide == "not_incident"


def test_the_25_new_messages():
    from scripts.feeling_check import CASES, run

    guides = [case["guide"] for case in CASES]
    assert [guides.count(g) for g in ("emotional_support", "emotional_support_other", "self_harm")] == [10, 5, 10]
    assert [row for row in run() if row[1] != row[2]] == []


def test_english_text_is_the_approved_one():
    fixed = REPLIES["emotional_support"]["english"]
    assert fixed.text == "I'm sorry you're going through this. You don't have to handle it alone."
    assert fixed.steps == (
        "Call Tele-MANAS on 14416 to talk to a trained counsellor.",
        "Tell someone you trust how you are feeling, and ask them to stay with you if you can.",
        "Plan to see a doctor or counsellor.",
        "If you feel you might hurt yourself or are in danger, call 112 now.",
    )


@pytest.mark.parametrize("key", ["emotional_support", "emotional_support_other"])
def test_translations(key):
    english = REPLIES[key]["english"]
    for language, fixed in REPLIES[key].items():
        assert len(fixed.steps) == len(english.steps) and fixed.question is None
        for one, other in zip((english.text, *english.steps), (fixed.text, *fixed.steps)):
            assert core.detect_language(other) == language and core._numbers(one) == core._numbers(other)
            assert not re.search(r"\b(?:tum|tu)\b|तुम|\bतू\b", other)


def test_page_and_desktop_are_plain_and_calm():
    script = (ROOT / "app/web/app.js").read_text(encoding="utf-8")
    assert 'const plain = critical || answer.guide.startsWith("emotional_support")' in script
    assert 'classList.toggle("calm", plain)' in script and 'classList.toggle("still", plain)' in script
    assert 'result.guide.startswith("emotional_support")' in (ROOT / "bob.py").read_text(encoding="utf-8")


MORE = json.loads((ROOT / "tests" / "feeling_messages_more.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", MORE, ids=lambda case: f"set{case['set']}")
def test_three_more_sets(case):
    result = core.rule_answer(case["message"])
    guide = result.guide if result else "none"
    if case["guide"] == "not_support":
        assert not guide.startswith(("emotional_support", "self_harm"))
    else:
        assert guide == case["guide"]


def test_a_tight_chest_feeling_stays_critical_even_with_sadness():
    assert core.rule_answer("mujhe bahut ghutan si lagti hai dil mein, udaas hoon").urgency == "critical"
