"""A 429 from Groq: no retry, fixed steps at once, and no wasted calls while the limit lasts."""

import asyncio
import json

import httpx
import pytest

from app import ai as ai_module
from app import core
from app.replies import REPLIES

MESSAGE = "I shared my OTP and money left my account"
FIXED = list(REPLIES["cyber_fraud"]["english"].steps)


class Groq:
    """A fake Groq server behind the real Groq client, so the client's own retries are tested too."""

    def __init__(self, limited=(), signs=()):
        self.limited, self.signs, self.models = set(limited), list(signs), []

    def __call__(self, request):
        body = json.loads(request.content)
        self.models.append(body["model"])
        if body["model"] in self.limited:
            return httpx.Response(429, headers={"retry-after": "30"}, json={"error": {"message": "limit"}})
        name = body["response_format"]["json_schema"]["name"]
        data = json.loads(body["messages"][1]["content"])
        answer = {
            "understanding": {"incident_type": "cyber_fraud", "danger_signs": self.signs, "guide_fits": True, "severity": "urgent", "is_incident": True, "user_role": "victim",
                              "known_facts": [], "unknown_facts": []},
            "draft": {"steps": data.get("approved_steps")},
            "verdict": {"safe": True},
        }[name]
        return httpx.Response(200, json={
            "id": "x", "object": "chat.completion", "created": 1, "model": body["model"],
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": json.dumps(answer)}}],
        })


@pytest.fixture
def clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(ai_module, "_now", lambda: now[0], raising=False)
    return now


def make_ai(server, monkeypatch):
    monkeypatch.setattr(ai_module, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.setenv("GROQ_API_KEY", "dummy")
    ai = ai_module.create_ai()
    ai._client = ai._client.copy(http_client=httpx.AsyncClient(transport=httpx.MockTransport(server)))
    return ai


def ask_all(ai, *messages):
    async def run():
        return [await core.answer(message, ai) for message in messages]

    return asyncio.run(run())


@pytest.mark.parametrize("model,calls", [(ai_module.WRITER_MODEL, 1), (ai_module.GUARD_MODEL, 3)])
def test_429_is_never_retried(model, calls, monkeypatch, clock):
    server = Groq(limited=[model])
    result, = ask_all(make_ai(server, monkeypatch), MESSAGE)
    assert (result.checked_by, result.steps) == ("fixed_steps", FIXED)
    assert len(server.models) == calls and server.models.count(model) == 1


def test_no_call_is_made_while_the_main_model_is_limited(monkeypatch, clock):
    server = Groq(limited=[ai_module.WRITER_MODEL])
    results = ask_all(make_ai(server, monkeypatch), MESSAGE, MESSAGE)
    assert [r.checked_by for r in results] == ["fixed_steps"] * 2
    assert len(server.models) == 1


def test_layer_1_still_looks_for_danger_while_the_guard_is_limited(monkeypatch, clock):
    server = Groq(limited=[ai_module.GUARD_MODEL])
    ai = make_ai(server, monkeypatch)
    ask_all(ai, MESSAGE)
    server.models.clear()
    server.signs = ["chest_pain"]
    ai._client = ai._client.copy(http_client=httpx.AsyncClient(transport=httpx.MockTransport(server)))
    result, = ask_all(ai, "please help my friend")
    assert result.urgency == "critical"
    assert server.models == [ai_module.WRITER_MODEL]  # Layer 1 only


def test_writer_is_skipped_while_the_guard_is_limited(monkeypatch, clock):
    server = Groq(limited=[ai_module.GUARD_MODEL])
    results = ask_all(make_ai(server, monkeypatch), MESSAGE, MESSAGE)
    assert results[1].checked_by == "fixed_steps"
    assert len(server.models) == 3 + 1  # The second message uses Layer 1 only.


def test_ai_is_used_again_after_the_wait(monkeypatch, clock):
    server = Groq(limited=[ai_module.GUARD_MODEL])
    ai = make_ai(server, monkeypatch)
    ask_all(ai, MESSAGE)
    server.limited.clear()
    clock[0] += 31
    ai._client = ai._client.copy(http_client=httpx.AsyncClient(transport=httpx.MockTransport(server)))
    assert ask_all(ai, MESSAGE)[0].checked_by == "two_layers"


def test_requests_stay_small(monkeypatch, clock):
    sent = []
    server = Groq()

    def record(request):
        sent.append(json.loads(request.content))
        return server(request)

    ask_all(make_ai(record, monkeypatch), MESSAGE)
    assert [r["reasoning_effort"] for r in sent] == ["low"] * 3
    assert all(r["max_completion_tokens"] <= 1800 for r in sent)
    # Only the approved steps of this incident are sent.
    for request in sent[1:]:
        assert FIXED[1] in request["messages"][1]["content"]
        assert REPLIES["road_accident"]["english"].steps[1] not in request["messages"][1]["content"]
