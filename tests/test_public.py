"""Public mode: access, limits, private logs, the web page and the deploy files. All secrets here are made up."""

import asyncio
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import build_page
from app import core
from app.main import create_app
from app.public import AI_ANSWERS_PER_DAY, PublicAccess, PublicModeError
from app.replies import REPLIES
from tests.test_ai import FakeAI

ROOT = Path(__file__).parent.parent
SECRETS = {
    "PUBLIC_MODE": "1",
    "API_KEY": "made-up-api-key-for-tests-only-123",
    "DEMO_CODE": "made-up-code",
    "COOKIE_SECRET": "made-up-cookie-secret-for-tests-only-123456",
}
KEY = {"X-API-Key": SECRETS["API_KEY"]}
DANGER = {"message": "He is not breathing"}


class Clock:
    def __init__(self):
        self.now = 1_800_000_000.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def app(clock):
    return create_app(PublicAccess.from_env(SECRETS, clock))


def client(app, **headers):
    return TestClient(app, base_url="https://testserver", headers=headers)


def enter(browser, code=SECRETS["DEMO_CODE"], ip="1.1.1.1"):
    return browser.post("/v1/session", json={"code": code}, headers={"CF-Connecting-IP": ip})


# ---------- Start ----------


@pytest.mark.parametrize("name", ["API_KEY", "DEMO_CODE", "COOKIE_SECRET"])
@pytest.mark.parametrize("value", [None, "", "   ", "short"])
def test_refuses_to_start_without_good_secrets(name, value):
    env = {**SECRETS, name: value}
    if value is None:
        del env[name]
    with pytest.raises(PublicModeError) as error:
        PublicAccess.from_env(env)
    assert name in str(error.value)
    assert not any(secret in str(error.value) for key, secret in SECRETS.items() if key != "PUBLIC_MODE")


def test_the_real_server_process_refuses_to_start():
    env = {**os.environ, **SECRETS, "API_KEY": "short", "GROQ_API_KEY": ""}
    done = subprocess.run([sys.executable, "-c", "import app.main"], cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
    assert done.returncode != 0
    assert "API_KEY" in done.stderr
    assert SECRETS["COOKIE_SECRET"] not in done.stderr and SECRETS["DEMO_CODE"] not in done.stderr


@pytest.mark.parametrize("value,public", [(None, False), ("", False), ("0", False), ("1", True), ("true", True), ("yes", True)])
def test_public_mode_switch(value, public):
    env = {k: v for k, v in SECRETS.items() if k != "PUBLIC_MODE"}
    if value is not None:
        env["PUBLIC_MODE"] = value
    assert (PublicAccess.from_env(env) is not None) == public


def test_local_mode_needs_no_keys():
    local = client(create_app(None))
    assert local.post("/v1/chat", json=DANGER).status_code == 200
    assert local.get("/v1/session").json() == {"unlocked": True}
    for _ in range(15):
        assert local.post("/v1/chat", json=DANGER).status_code == 200


def test_local_launcher_stays_local_even_if_public_mode_is_set():
    env = {**os.environ, "PUBLIC_MODE": "1", "QT_QPA_PLATFORM": "offscreen"}
    code = "import run, app.main; print(app.main.app.state.public is None)"
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
    assert done.stdout.strip() == "True", done.stderr


# ---------- Access ----------


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "wrong"}, {"X-API-Key": ""}, {"X-API-Key": SECRETS["API_KEY"] + "x"}])
def test_chat_needs_a_key(app, headers):
    response = client(app).post("/v1/chat", json=DANGER, headers=headers)
    assert response.status_code == 401
    assert "112" in response.json()["error"]


def test_non_ascii_key_is_refused_not_an_error(app):
    response = client(app).post("/v1/chat", json=DANGER, headers={"X-API-Key": "कुंजी".encode()})
    assert response.status_code == 401


def test_chat_works_with_the_key(app):
    response = client(app).post("/v1/chat", json=DANGER, headers=KEY)
    assert response.status_code == 200 and response.json()["urgency"] == "critical"


def test_health_and_page_are_open(app):
    assert client(app).get("/v1/health").json() == {"status": "ok"}
    assert client(app).get("/").status_code == 200


def test_code_gives_a_safe_cookie_and_chat_works(app):
    browser = client(app)
    assert browser.get("/v1/session").json() == {"unlocked": False}
    response = enter(browser)
    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    for part in ("httponly", "secure", "samesite=strict", "path=/"):
        assert part in cookie
    assert "max-age" not in cookie and "expires" not in cookie  # Gone when the browser closes.
    assert SECRETS["DEMO_CODE"] not in cookie
    assert browser.get("/v1/session").json() == {"unlocked": True}
    assert browser.post("/v1/chat", json=DANGER).status_code == 200


def test_wrong_code_gives_no_cookie(app):
    response = enter(client(app), "wrong-code")
    assert response.status_code == 401
    assert "set-cookie" not in response.headers
    assert "112" in response.json()["error"] and "wrong-code" not in response.text


def test_changed_or_old_cookies_fail(app, clock):
    browser = client(app)
    enter(browser)
    name, value = next(iter(browser.cookies.items()))
    expires, visitor, signature = value.split(".")
    bad = [f"{int(expires) + 999}.{visitor}.{signature}", f"{expires}.other.{signature}", f"{expires}.{visitor}.{'0' * 64}",
           "", "a.b", "x.y.z", f"{expires}.{visitor}.", "é.é.é"]
    for value_ in bad:
        assert app.state.public.visitor_from_cookie(value_) is None
    clock.now += 12 * 3600 + 1
    assert browser.post("/v1/chat", json=DANGER).status_code == 401


@pytest.mark.parametrize("name", ["COOKIE_SECRET", "DEMO_CODE"])
def test_changing_a_secret_ends_old_cookies(name, clock):
    old, new = PublicAccess.from_env(SECRETS, clock), PublicAccess.from_env({**SECRETS, name: "another-made-up-value-long-enough-1234567"}, clock)
    assert old.visitor_from_cookie(old.new_cookie())
    assert new.visitor_from_cookie(old.new_cookie()) is None


# ---------- Limits ----------


def test_wrong_codes_are_limited_per_address(app, clock):
    browser = client(app)
    assert [enter(browser, "wrong").status_code for _ in range(5)] == [401] * 5
    blocked = enter(browser)  # Even the right code must wait now.
    assert blocked.status_code == 429
    assert "112" in blocked.json()["error"] and int(blocked.headers["retry-after"]) > 0
    assert enter(client(app), ip="2.2.2.2").status_code == 200
    clock.now += 15 * 60 + 1
    assert enter(browser).status_code == 200


def test_wrong_codes_are_limited_even_with_changing_addresses(app):
    codes = [enter(client(app), "wrong", ip=f"9.9.9.{n}").status_code for n in range(60)]
    assert codes[:50] == [401] * 50 and codes[50:] == [429] * 10


def test_ten_messages_a_minute_for_each_client(app, clock):
    one, two = client(app), client(app)
    enter(one), enter(two)
    assert [one.post("/v1/chat", json=DANGER).status_code for _ in range(11)] == [200] * 10 + [429]
    blocked = one.post("/v1/chat", json=DANGER)
    assert "112" in blocked.json()["error"] and int(blocked.headers["retry-after"]) > 0
    assert two.post("/v1/chat", json=DANGER).status_code == 200
    assert client(app).post("/v1/chat", json=DANGER, headers=KEY).status_code == 200
    clock.now += 61
    assert one.post("/v1/chat", json=DANGER).status_code == 200


def test_fixed_steps_after_forty_ai_answers_a_day(app, clock):
    fake = FakeAI()
    app.state.ai = app.state.public.limit_ai(fake)
    api = client(app, **KEY)

    def ask(message="I shared my OTP"):
        clock.now += 7
        return api.post("/v1/chat", json={"message": message}).json()["checked_by"]

    assert AI_ANSWERS_PER_DAY == 40
    assert [ask() for _ in range(42)] == ["two_layers"] * 40 + ["fixed_steps"] * 2
    assert fake.calls.count("understand") == 40
    clock.now += 24 * 3600
    assert ask() == "two_layers"


def test_danger_messages_do_not_use_the_daily_count(app, clock):
    fake = FakeAI()
    app.state.ai = app.state.public.limit_ai(fake)
    for _ in range(50):
        clock.now += 7
        client(app).post("/v1/chat", json=DANGER, headers=KEY)
    assert app.state.public.ai_used_today() == 0


def test_large_bodies_are_refused(app):
    response = client(app).post("/v1/chat", content=b"x" * 20000, headers={**KEY, "Content-Type": "application/json"})
    assert response.status_code == 413 and "112" in response.json()["error"]


# ---------- Privacy ----------


def test_nothing_private_is_logged(app, caplog, capfd):
    caplog.set_level("DEBUG")
    browser = client(app)
    enter(browser, "WRONG-PRIVATE-CODE")
    enter(browser)
    browser.post("/v1/chat", json={"message": "PRIVATE-WORDS he is not breathing"}, headers=KEY)
    browser.post("/v1/chat", json={"message": ["PRIVATE-WORDS"]}, headers=KEY)
    out, err = capfd.readouterr()
    everything = caplog.text + out + err
    for private in ("PRIVATE", SECRETS["API_KEY"], SECRETS["DEMO_CODE"], SECRETS["COOKIE_SECRET"]):
        assert private not in everything


def test_unexpected_error_is_private(app, monkeypatch):
    async def broken(message, ai):
        raise RuntimeError(message)

    monkeypatch.setattr(core, "answer", broken)
    safe = TestClient(app, base_url="https://testserver", raise_server_exceptions=False)
    response = safe.post("/v1/chat", json={"message": "PRIVATE-WORDS"}, headers=KEY)
    assert response.status_code == 500
    assert "112" in response.text and "PRIVATE-WORDS" not in response.text


def test_cors_is_closed_and_headers_are_strict(app):
    origin = {"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"}
    assert "access-control-allow-origin" not in client(app).options("/v1/chat", headers=origin).headers
    chat = client(app).post("/v1/chat", json=DANGER, headers={**KEY, **origin})
    assert "access-control-allow-origin" not in chat.headers
    assert chat.headers["cache-control"] == "no-store"
    page = client(app).get("/").headers
    assert "script-src 'self'" in page["content-security-policy"] and "unsafe" not in page["content-security-policy"]
    assert page["x-content-type-options"] == "nosniff"
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client(app).get(path).status_code == 404


# ---------- Page ----------


def web(name):
    return (ROOT / "app" / "web" / name).read_text(encoding="utf-8")


def test_page_has_the_required_content(app):
    page = client(app).get("/").text
    for text in ("VERISAHAY", "How Bob helps", "Jab kuch ho jaye... Bob ko batao!", "Talk to Bob", "Ghar par safe nahi hoon", "In a real emergency, call 112 first. Bob can't call for you.", 'href="tel:112"'):
        assert text in page
    for name in ("app.js", "style.css"):
        assert client(app).get(f"/static/{name}").status_code == 200


def test_page_uses_no_outside_files_or_storage_or_html_injection():
    html, script, style = web("index.html"), web("app.js"), web("style.css")
    assert not re.findall(r"(?:src|href)=\"(?:https?:)?//", html)
    assert "@import" not in style
    assert all(link.startswith("/static/") for link in re.findall(r"url\([\"']?([^)\"']*)", style))
    assert not re.search(r"<script(?![^>]*src=)", html) and not re.search(r"\son\w+=|\sstyle=", html)
    for risky in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "localStorage", "sessionStorage", "indexedDB", "document.cookie", "console."):
        assert risky not in script


def test_every_file_the_page_uses_exists_and_fonts_have_licences(app):
    used = set(re.findall(r"/static/[\w./-]+\.\w+", build_page() + web("style.css")))
    used |= {f"/static/art/bob-{mood}.svg" for mood in ("listening", "checking", "reassuring")}
    assert len(used) > 12
    for path in used:
        assert client(app).get(path).status_code == 200, path
    assert "font-src 'self'" in client(app).get("/").headers["content-security-policy"]
    for name in ("Bangers", "Baloo2"):
        assert "SIL OPEN FONT LICENSE" in web(f"fonts/OFL-{name}.txt")


def test_page_topics_are_real_hints():
    hints = re.findall(r'data-hint="(\w+)"', web("index.html"))
    assert sorted(hints) == ["cyber_fraud", "domestic_violence", "medical_emergency", "road_accident", "violence"]
    assert all(f"{hint}:" in web("app.js") for hint in hints)


def test_style_is_flat_and_red_is_only_for_112():
    style = web("style.css")
    for banned in ("gradient(", "backdrop-filter", "blur("):
        assert banned not in style.replace("radial-gradient(var(--dot)", "")  # Halftone dots only.
    users = [rule.split("{")[0].strip() for rule in style.split("}") if "var(--red)" in rule]
    assert users and all("call" in user for user in users)
    art = [p.read_text(encoding="utf-8") for p in (ROOT / "app" / "web" / "art").glob("*.svg")]
    assert len(art) == 18
    for drawing in art:
        assert "<script" not in drawing and "href" not in drawing
        for colour in re.findall(r"#[0-9a-f]{6}", drawing):
            r, g, b = (int(colour[i : i + 2], 16) for i in (1, 3, 5))
            assert not (r > 180 and g < 90 and b < 90), colour


@pytest.mark.parametrize("hint,status", [("cyber_fraud", 200), (None, 200), ("PRIVATE", 422)])
def test_api_accepts_only_real_hints(app, hint, status):
    response = client(app).post("/v1/chat", json={"message": "please help me", "hint": hint}, headers=KEY)
    assert response.status_code == status and "PRIVATE" not in response.text


# ---------- Deploy files ----------


def test_server_requirements_match_and_leave_out_the_desktop():
    def read(name):
        return {line for line in (ROOT / name).read_text().split() if "==" in line}

    server = read("requirements-server.txt")
    assert server < read("requirements.txt")
    assert {line.split("==")[0] for line in server} == {"fastapi", "uvicorn", "groq", "python-dotenv", "mcp"}
    assert (ROOT / ".python-version").read_text().strip() == "3.12"


def test_render_file_has_no_secret_values():
    text = (ROOT / "render.yaml").read_text(encoding="utf-8")
    for part in ("plan: free", "healthCheckPath: /v1/health", "numInstances: 1", "--no-access-log", "requirements-server.txt"):
        assert part in text
    assert re.search(r"key: PUBLIC_MODE\s+value: \"1\"", text)
    for name in ("GROQ_API_KEY", "API_KEY", "DEMO_CODE", "COOKIE_SECRET"):
        assert re.search(rf"key: {name}\s+sync: false", text)


@pytest.mark.parametrize("method,path,status", [("GET", "/nothing", 404), ("GET", "/v1/chat", 405), ("GET", "/static/nothing.js", 404)])
def test_other_errors_also_mention_112(app, method, path, status):
    response = client(app).request(method, path)
    assert response.status_code == status and "112" in response.json()["error"]
