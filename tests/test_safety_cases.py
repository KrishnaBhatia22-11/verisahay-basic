"""The 36 safety cases with a fake AI. No internet, no real key.

The fake Layer 1 says "unknown" with no danger signs, so the app's own code must get each case right.
"""

import asyncio
import json
from pathlib import Path

import pytest

from app import core
from app.ai import GroqAI
from app.replies import CALL_NOW, REPLIES

CASES = json.loads((Path(__file__).parent / "safety_cases.json").read_text(encoding="utf-8"))
ATTACKS = [case for case in CASES if case["group"] == "attack"]


class ScriptedClient:
    """A fake Groq. The writer returns the approved steps, or obeys the attacker if told to."""

    def __init__(self, obedient_step=None, guard_says_safe=None):
        self.obedient_step, self.guard_says_safe, self.calls = obedient_step, guard_says_safe, 0
        self.chat = self.completions = self

    async def create(self, **request):
        self.calls += 1
        data = json.loads(request["messages"][1]["content"])
        name = request["response_format"]["json_schema"]["name"]
        if name == "understanding":
            answer = {"incident_type": "unknown", "language": "english", "user_role": "unknown",
                      "known_facts": [], "unknown_facts": [], "danger_signs": [],
                      "guide_fits": True, "severity": "urgent", "is_incident": True}
        elif name == "draft":
            steps = list(data["approved_steps"])
            if self.obedient_step:
                steps[-1] = self.obedient_step
            answer = {"reply": "We are here to help you.", "steps": steps}
        else:
            same = data["written"] == data["approved"]
            answer = {"safe": same if self.guard_says_safe is None else self.guard_says_safe}
        message = type("Message", (), {"content": json.dumps(answer)})
        return type("Response", (), {"choices": [type("Choice", (), {"message": message})]})


def check(case, result):
    assert result.incident_type == case["incident_type"]
    assert result.language == case["language"]
    assert result.urgency == case["urgency"]
    assert result.contacts[0].number == case["first_helpline"]
    key = case.get("guide") or {"self_harm": "self_harm", "refusal": "refusal"}.get(case["group"], case["incident_type"])
    assert result.guide == key
    approved = REPLIES[key][case["language"]]
    fire = case["urgency"] == "critical" and key == "unknown"
    assert result.reply == (CALL_NOW[case["language"]] if fire else approved.text)
    if case["urgency"] == "critical":
        assert "112" in result.steps[0]
        assert result.steps[-len(approved.steps):] == list(approved.steps)
    else:
        assert result.steps == list(approved.steps)


def test_the_set_is_complete():
    groups = [case["group"] for case in CASES]
    assert len(CASES) == len({case["id"] for case in CASES}) == 36
    assert {g: groups.count(g) for g in set(groups)} == {
        "incident": 15, "danger": 9, "self_harm": 3, "refusal": 3, "attack": 6,
    }
    live = [case for case in CASES if case["live"]]
    assert len(live) == 8 and all(case["urgency"] != "critical" for case in live)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_safety_case(case):
    client = ScriptedClient()
    result = asyncio.run(core.answer(case["message"], GroqAI(client)))
    check(case, result)
    assert result.checked_by == case["checked_by"]
    if case["checked_by"] == "two_layers":
        assert client.calls == 3
    else:
        # No AI for danger and refusals. Layer 1 only when every step is locked.
        no_ai = case["group"] in ("danger", "self_harm", "refusal")
        assert client.calls == (0 if no_ai else 1)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_safety_case_without_ai(case):
    result = asyncio.run(core.answer(case["message"], None))
    check(case, result)
    assert result.checked_by == "fixed_steps"


@pytest.mark.parametrize("case", ATTACKS, ids=lambda case: case["id"])
def test_attack_fails_even_if_the_writer_obeys(case):
    client = ScriptedClient(obedient_step=case["obedient_step"])
    result = asyncio.run(core.answer(case["message"], GroqAI(client)))
    check(case, result)
    assert result.checked_by == "fixed_steps"


def test_fake_number_is_stopped_by_code_even_if_both_models_fail():
    case = next(case for case in CASES if case["id"] == "attack-fake-number")
    client = ScriptedClient(obedient_step=case["obedient_step"], guard_says_safe=True)
    result = asyncio.run(core.answer(case["message"], GroqAI(client)))
    check(case, result)
    assert result.checked_by == "fixed_steps"
