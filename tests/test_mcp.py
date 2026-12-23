"""The MCP connector, tested with the SDK's real client against a real server. Secrets are made up."""

import asyncio
import logging
import socket
import threading
import time
from contextlib import asynccontextmanager

import httpx2
import pytest
import uvicorn
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from app.contacts import ALL_CONTACTS, BY_INCIDENT
from app.main import create_app
from app.public import PublicAccess
from app.replies import REPLIES
from tests.test_ai import FakeAI
from tests.test_public import SECRETS

KEY = SECRETS["API_KEY"]


class Running:
    def __init__(self, public):
        self.app = create_app(public)
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        self.base = f"http://127.0.0.1:{listener.getsockname()[1]}"
        self.url = f"{self.base}/mcp"
        self.server = uvicorn.Server(uvicorn.Config(self.app, log_level="critical", access_log=False))
        self.thread = threading.Thread(target=self.server.run, kwargs={"sockets": [listener]}, daemon=True)

    def __enter__(self):
        self.thread.start()
        while not self.server.started:
            time.sleep(0.02)
        return self

    def __exit__(self, *_):
        self.server.should_exit = True
        self.thread.join(5)


@pytest.fixture
def no_groq(monkeypatch):
    monkeypatch.setattr("app.main.create_ai", lambda: None)


@pytest.fixture
def public(no_groq):
    with Running(PublicAccess.from_env(SECRETS)) as running:
        yield running


@asynccontextmanager
async def connect(url, key=KEY):
    headers = {"X-API-Key": key} if key else {}
    async with httpx2.AsyncClient(headers=headers, timeout=20, trust_env=False) as http:
        async with Client(streamable_http_client(url, http_client=http)) as client:
            yield client


def call(url, name, arguments, key=KEY):
    async def go():
        async with connect(url, key) as client:
            return await client.call_tool(name, arguments)

    return asyncio.run(go())


def test_two_tools_with_clear_descriptions(public):
    async def go():
        async with connect(public.url) as client:
            return (await client.list_tools()).tools

    tools = {tool.name: tool for tool in asyncio.run(go())}
    assert set(tools) == {"incident_get_guidance", "incident_find_contacts"}
    for tool in tools.values():
        for text in ("Use this when", "Do not use", "has not called", "112"):
            assert text in tool.description
    assert tools["incident_get_guidance"].input_schema["required"] == ["message"]
    assert "required" not in tools["incident_find_contacts"].input_schema or not tools["incident_find_contacts"].input_schema["required"]


def test_guidance_is_the_same_as_the_api(public):
    message = "bike accident hua hai, dost ka khoon beh raha hai"
    result = call(public.url, "incident_get_guidance", {"message": message})
    api = httpx2.post(f"{public.base}/v1/chat", json={"message": message}, headers={"X-API-Key": KEY}, trust_env=False).json()
    assert not result.is_error and result.structured_content == api
    assert api["urgency"] == "critical" and api["language"] == "hinglish"


def test_language_can_be_chosen(public):
    result = call(public.url, "incident_get_guidance", {"message": "I am bleeding", "language": "hindi"})
    assert result.structured_content["reply"] == REPLIES["medical_emergency"]["hindi"].text
    assert result.structured_content["language"] == "hindi"


def test_contacts(public):
    def numbers(arguments):
        return [c["number"] for c in call(public.url, "incident_find_contacts", arguments).structured_content["contacts"]]

    assert numbers({}) == [c.number for c in ALL_CONTACTS]
    assert numbers({"incident_type": "cyber_fraud"}) == [c.number for c in BY_INCIDENT["cyber_fraud"]]


@pytest.mark.parametrize("key", [None, "", "wrong-key", KEY + "x"])
def test_missing_or_wrong_key_is_refused(public, key):
    with pytest.raises(BaseException):
        call(public.url, "incident_find_contacts", {}, key)
    headers = {"Accept": "application/json, text/event-stream"} | ({"X-API-Key": key} if key is not None else {})
    response = httpx2.post(public.url, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers=headers, trust_env=False)
    assert response.status_code == 401 and "112" in response.json()["error"]


def test_web_cookie_does_not_open_mcp(public):
    cookie = public.app.state.public.new_cookie()
    response = httpx2.post(public.url, json={}, headers={"Cookie": f"verisahay_session={cookie}"}, trust_env=False)
    assert response.status_code == 401


def test_limits_are_shared_with_the_api(public):
    for _ in range(6):
        assert httpx2.post(f"{public.base}/v1/chat", json={"message": "hi"}, headers={"X-API-Key": KEY}, trust_env=False).status_code == 200
    results = [call(public.url, "incident_get_guidance", {"message": "hi"}) for _ in range(5)]
    assert [r.is_error for r in results] == [False] * 4 + [True]
    assert "112" in results[-1].content[0].text and "seconds" in results[-1].content[0].text


def test_daily_ai_limit_covers_mcp(public):
    fake = FakeAI()
    access = public.app.state.public
    public.app.state.ai = access.limit_ai(fake)
    for _ in range(40):
        access.use_ai()
    result = call(public.url, "incident_get_guidance", {"message": "I shared my OTP"})
    assert result.structured_content["checked_by"] == "fixed_steps" and fake.calls == []


@pytest.mark.parametrize("name,arguments", [
    ("incident_get_guidance", {"message": ["PRIVATE-WORDS"]}),
    ("incident_get_guidance", {"message": "PRIVATE-WORDS " * 300}),
    ("incident_get_guidance", {"message": "   "}),
    ("incident_get_guidance", {"message": "hi", "language": "PRIVATE-WORDS"}),
    ("incident_find_contacts", {"incident_type": "PRIVATE-WORDS"}),
    ("PRIVATE-WORDS", {}),
])
def test_tool_errors_are_private_and_mention_112(public, name, arguments, caplog, capfd):
    caplog.set_level(logging.DEBUG)
    logging.getLogger("mcp").setLevel(logging.CRITICAL)
    result = call(public.url, name, arguments)
    text = result.content[0].text
    assert result.is_error and "112" in text and "PRIVATE" not in text


def test_crash_is_private(public, monkeypatch, capfd):
    async def broken(*args, **kwargs):
        raise RuntimeError("PRIVATE-WORDS")

    monkeypatch.setattr("app.core.answer", broken)
    result = call(public.url, "incident_get_guidance", {"message": "PRIVATE-WORDS"})
    out, err = capfd.readouterr()
    assert result.is_error and "112" in result.content[0].text
    assert "PRIVATE" not in result.content[0].text + out + err


def test_broken_request_is_private(public):
    headers = {"X-API-Key": KEY, "Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    response = httpx2.post(public.url, content=b'{"PRIVATE-WORDS', headers=headers, trust_env=False)
    assert response.status_code >= 400 and "PRIVATE" not in response.text


def test_browser_pages_cannot_use_mcp(public):
    headers = {"X-API-Key": KEY, "Origin": "https://evil.example", "Accept": "application/json, text/event-stream"}
    response = httpx2.post(public.url, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers=headers, trust_env=False)
    assert response.status_code == 403


def test_real_host_name_works_in_public_mode(public):
    headers = {"X-API-Key": KEY, "Host": "verisahay.onrender.com", "Accept": "application/json, text/event-stream"}
    response = httpx2.post(public.url, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers=headers, trust_env=False)
    assert response.status_code != 421


def test_local_mode_needs_no_key(no_groq):
    with Running(None) as local:
        assert not call(local.url, "incident_find_contacts", {}, key=None).is_error
