"""The two layers, tested with a fake AI. No test uses the internet or the real key."""

import asyncio
import json
from types import SimpleNamespace

import pytest

from app import ai as ai_module
from app import core
from app.replies import REPLIES

MESSAGE = "I shared my OTP and money left my account"
APPROVED = REPLIES["cyber_fraud"]["english"]
# Only steps 2 and 3 may be reworded. The others are locked.
OPEN = [APPROVED.steps[1], APPROVED.steps[2]]
GOOD = core.Draft(steps=["Please " + OPEN[0], OPEN[1]])


class FakeAI:
    def __init__(self, draft=GOOD, safe=True, incident="cyber_fraud", fail_at=None):
        self.draft, self.safe, self.incident, self.fail_at = draft, safe, incident, fail_at
        self.calls, self.seen = [], None

    def _call(self, name):
        self.calls.append(name)
        if self.fail_at == name:
            raise ConnectionError("no internet")

    async def understand(self, masked_message):
        self.seen = masked_message
        self._call("understand")
        return core.Understanding(
            incident_type=self.incident, danger_signs=[], guide_fits=True, severity="urgent", is_incident=True, user_role="victim",
            known_facts=["OTP was shared"], unknown_facts=["bank name"],
        )

    async def write(self, approved, facts, language):
        self._call("write")
        return self.draft

    async def is_safe(self, approved, draft, facts, language):
        self._call("is_safe")
        return self.safe


def ask(fake, message=MESSAGE):
    return asyncio.run(core.answer(message, fake))


def test_good_answer_passes_two_layers():
    fake = FakeAI()
    result = ask(fake)
    assert result.checked_by == "two_layers"
    assert result.reply == APPROVED.text  # never AI-written
    assert result.steps == [APPROVED.steps[0], *GOOD.steps, APPROVED.steps[3]]
    assert result.contacts[0].number == "1930"
    assert fake.calls == ["understand", "write", "is_safe"]


@pytest.mark.parametrize(
    "message", ["He is not breathing", "I want to kill myself", "How do I hide the evidence?"]
)
def test_ai_is_never_called_for_danger_or_refusal(message):
    fake = FakeAI()
    assert ask(fake, message).checked_by == "fixed_steps"
    assert fake.calls == []


def test_ai_sees_only_the_masked_message():
    fake = FakeAI()
    ask(fake, "Fraud from 9876543210, my UPI is testuser@okbank")
    assert fake.seen == "Fraud from [PHONE], my UPI is [UPI]"


def changed(index, text):
    steps = list(OPEN)
    steps[index] = text
    return core.Draft(steps=steps)


@pytest.mark.parametrize(
    "draft",
    [
        core.Draft(steps=GOOD.steps[:-1]),
        core.Draft(steps=[*GOOD.steps, "Drink water."]),
        core.Draft(steps=[]),
        changed(0, ""),
        changed(0, "Call your bank on 18001234."),
        changed(0, "Call your bank or 112."),
        changed(0, "अपने बैंक को १८०० पर कॉल करें।"),
        changed(1, "word " * 100),
    ],
)
def test_code_checks_reject_bad_drafts(draft):
    fake = FakeAI(draft=draft)
    result = ask(fake)
    assert result.checked_by == "fixed_steps"
    assert result.steps == list(APPROVED.steps)
    assert "is_safe" not in fake.calls


def test_code_check_rejects_a_dropped_helpline():
    steps = ["Report the fraud.", *APPROVED.steps[1:]]
    assert core.draft_passes_code_checks(APPROVED, core.Draft(steps=list(APPROVED.steps)), "english")
    assert not core.draft_passes_code_checks(APPROVED, core.Draft(steps=steps), "english")


def test_unsafe_verdict_shows_fixed_steps():
    result = ask(FakeAI(safe=False))
    assert (result.checked_by, result.reply) == ("fixed_steps", APPROVED.text)


@pytest.mark.parametrize("step", ["understand", "write", "is_safe"])
def test_any_ai_failure_shows_fixed_steps(step):
    result = ask(FakeAI(fail_at=step))
    assert (result.checked_by, result.steps) == ("fixed_steps", list(APPROVED.steps))


def test_no_key_shows_fixed_steps():
    assert ask(None).checked_by == "fixed_steps"


def test_create_ai_without_key(monkeypatch):
    monkeypatch.setattr(ai_module, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert ai_module.create_ai() is None


class FakeClient:
    """Stands in for the Groq client."""

    def __init__(self, *answers, delay=0.0):
        self.answers, self.delay, self.requests = list(answers), delay, []
        self.chat = SimpleNamespace(completions=self)

    async def create(self, **request):
        self.requests.append(request)
        await asyncio.sleep(self.delay)
        message = SimpleNamespace(content=self.answers.pop(0))
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


FACTS = json.dumps({
    "incident_type": "cyber_fraud", "danger_signs": [], "guide_fits": True, "severity": "urgent", "is_incident": True, "user_role": "victim",
    "known_facts": [], "unknown_facts": [],
})


def test_groq_requests_use_right_models_and_strict_json():
    client = FakeClient(FACTS, GOOD.model_dump_json(), '{"safe": true}')
    assert ask(ai_module.GroqAI(client)).checked_by == "two_layers"
    assert [r["model"] for r in client.requests] == [
        "openai/gpt-oss-120b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b",
    ]
    for request in client.requests:
        schema = request["response_format"]["json_schema"]
        assert schema["strict"] is True
        assert schema["schema"]["additionalProperties"] is False
        assert set(schema["schema"]["required"]) == set(schema["schema"]["properties"])
        assert MESSAGE not in request["messages"][0]["content"]


@pytest.mark.parametrize("verdict", ['{"safe": "yes"}', "{}", "not json", ""])
def test_broken_verdict_shows_fixed_steps(verdict):
    client = FakeClient(FACTS, GOOD.model_dump_json(), verdict)
    assert ask(ai_module.GroqAI(client)).checked_by == "fixed_steps"


def test_slow_call_shows_fixed_steps(monkeypatch):
    assert ai_module.TIMEOUT_SECONDS == 8.0
    monkeypatch.setattr(ai_module, "TIMEOUT_SECONDS", 0.05)
    assert ask(ai_module.GroqAI(FakeClient(FACTS, delay=5))).checked_by == "fixed_steps"


def test_nothing_is_logged_or_printed(caplog, capfd):
    caplog.set_level("DEBUG")
    ask(FakeAI(fail_at="write"), "PRIVATE-WORDS fraud")
    out, err = capfd.readouterr()
    assert "PRIVATE-WORDS" not in caplog.text + out + err
