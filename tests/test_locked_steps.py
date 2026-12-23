"""Steps with a number or a safety condition are shown exactly as approved. The AI never sees them."""

import asyncio
import json

import pytest

from app import core
from app.ai import GroqAI
from app.replies import REPLIES
from tests.test_ai import FakeClient

# Which steps the writer may reword. Written by hand from the approved English text.
OPEN = {
    "road_accident": [1, 2],
    "medical_emergency": [1],
    "violence": [],
    "domestic_violence": [],  # "Stay away from the kitchen and weapons" is a warning like "do not".
    "cyber_fraud": [2],  # "The number on your card" protects people from fake bank numbers.
    "unknown": [],
}
MESSAGES = {
    "road_accident": {"english": "my car hit a pole", "hinglish": "gaadi ki takkar ho gayi", "hindi": "कार की टक्कर हो गई"},
    "medical_emergency": {"english": "my mother has a fever", "hinglish": "meri maa ko bukhar hai", "hindi": "मेरी माँ को बुखार है"},
    "cyber_fraud": {"english": "I shared my OTP", "hinglish": "mere paise kat gaye", "hindi": "मेरे पैसे कट गए"},
    "violence": {"english": "a man is threatening me", "hinglish": "ek aadmi dhamki de raha hai", "hindi": "एक आदमी धमकी दे रहा है"},
    "domestic_violence": {"english": "my husband beats me", "hinglish": "mere pati mujhe maarte hain", "hindi": "मेरे पति मुझे मारते हैं"},
    "unknown": {"english": "please listen", "hinglish": "meri baat suno", "hindi": "मेरी बात सुनो"},
}
CASES = [(incident, language) for incident in OPEN for language in ("english", "hinglish", "hindi")]


@pytest.mark.parametrize("incident", OPEN)
def test_the_right_steps_are_open(incident):
    assert core.open_steps(incident) == OPEN[incident]


def test_every_step_with_a_number_is_locked():
    for incident in OPEN:
        for fixed in REPLIES[incident].values():
            for index in core.open_steps(incident):
                assert not any(letter.isdigit() for letter in fixed.steps[index])


@pytest.mark.parametrize("text", [
    "Move them only if there is fire.", "Call as soon as it is safe.", "Wait unless told.", "Do not run.",
    "Don't pay.", "Never share a PIN.", "Call 181.", "Call the bank on the number on your card.", "If you can, leave.", "Stay away from the road.", "Wait until help is there.",
])
def test_numbers_and_safety_conditions_lock_a_step(text):
    assert core.is_locked(text)


@pytest.mark.parametrize("incident,language", CASES)
def test_locked_steps_never_change_and_are_never_sent(incident, language):
    fixed = REPLIES[incident][language]
    open_now = OPEN[incident]
    suffix = {"english": " Now.", "hinglish": " Abhi.", "hindi": " अभी।"}[language]
    written = [fixed.steps[i] + suffix for i in open_now]
    client = FakeClient(
        json.dumps({"incident_type": incident, "danger_signs": [], "guide_fits": True, "severity": "urgent", "is_incident": True, "user_role": "victim", "known_facts": [], "unknown_facts": []}),
        json.dumps({"steps": written}), '{"safe": true}',
    )
    result = asyncio.run(core.answer(MESSAGES[incident][language], GroqAI(client)))
    expected = list(fixed.steps)
    for index, step in zip(open_now, written):
        expected[index] = step
    assert result.steps == expected
    assert (result.incident_type, result.language) == (incident, language)
    if open_now:
        assert result.checked_by == "two_layers"
        for request in client.requests[1:]:
            sent = request["messages"][1]["content"]
            for index, step in enumerate(fixed.steps):
                assert (step in sent) == (index in open_now)
    else:
        assert result.checked_by == "fixed_steps"
        assert len(client.requests) == 1  # Nothing to reword: no writer and no guard.


def test_writer_cannot_return_the_locked_steps_too():
    fixed = REPLIES["cyber_fraud"]["english"]
    client = FakeClient(
        json.dumps({"incident_type": "cyber_fraud", "danger_signs": [], "guide_fits": True, "severity": "urgent", "is_incident": True, "user_role": "victim", "known_facts": [], "unknown_facts": []}),
        json.dumps({"steps": list(fixed.steps)}), '{"safe": true}',
    )
    result = asyncio.run(core.answer("I shared my OTP", GroqAI(client)))
    assert (result.checked_by, result.steps) == ("fixed_steps", list(fixed.steps))
