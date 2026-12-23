"""Calm-word rules, things stuck in a wound, the 112 question, reason codes and the new page wording."""

import asyncio
import json
import logging
import re
from pathlib import Path

import pytest

from app import core
from app.ai import GroqAI, LimitReached
from app.contacts import CHILD, CYBER_FRAUD, EMERGENCY, WOMEN
from app.public import DailyLimit
from app.replies import CALL_NOW, REPLIES
from tests.test_ai import FakeAI, FakeClient

ROOT = Path(__file__).resolve().parent.parent
LANGUAGES = ("english", "hindi", "hinglish")
FIRST_112 = "In a real emergency, call 112 first. Bob can't call for you."


def ask(message, **facts):
    layer1 = {"incident_type": "road_accident", "danger_signs": [], "guide_fits": True, "severity": "minor", "is_incident": True,
              "user_role": "unknown", "known_facts": [], "unknown_facts": [], **facts}
    client = FakeClient(json.dumps(layer1), "{}", "{}")
    return asyncio.run(core.answer(message, GroqAI(client))), client.requests


# ---------- 5: do not repeat the question ----------


@pytest.mark.parametrize("message", [
    "He is not breathing", "no pulse", "she is unconscious", "bike accident, he is unconscious", "saans nahi le raha", "behosh hai", "वह बेहोश है", "साँस नहीं आ रही",
])
def test_asks_about_the_112_call_when_breathing_is_already_known(message):
    result, _ = ask(message)
    assert result.next_question == core.ON_PHONE_WITH_112[result.language]
    assert "112" in result.next_question and "112" in result.steps[0]


def test_other_critical_messages_keep_their_question():
    assert ask("he has chest pain")[0].next_question == REPLIES["medical_emergency"]["english"].question
    assert ask("someone has a gun")[0].next_question == REPLIES["violence"]["english"].question


# ---------- 6: only vehicle damage ----------

DAMAGE = [
    "My scooter hit a wall and the mirror is broken", "my car has a small dent", "My bike hit a pole, the headlight is broken", "The bumper of my car is damaged",
    "my car hit the gate and the side mirror broke", "meri car deewar se takra gayi, bumper toot gaya", "mera scooter deewar se takra gaya aur sheesha toot gaya",
    "gaadi mein dent aa gaya", "मेरी कार दीवार से टकरा गई और शीशा टूट गया", "मेरी गाड़ी में डेंट आ गया", "मेरा स्कूटर खंभे से टकरा गया, लाइट टूट गई है",
]


@pytest.mark.parametrize("message", DAMAGE)
def test_vehicle_damage_gets_its_own_reply_without_ai(message):
    result, requests = ask(message, severity="critical")
    fixed = REPLIES["road_damage"][core.detect_language(message)]
    assert (result.guide, result.incident_type, result.urgency, result.checked_by) == ("road_damage", "road_accident", "high", "fixed_steps")
    assert (result.reply, result.steps, result.next_question) == (fixed.text, list(fixed.steps), fixed.question)
    assert result.contacts[0].number == "112" and requests == []


DOUBT = [
    "I was hit by a car and the mirror is broken", "was hit, my scooter mirror is broken", "my car hit a man and the mirror is broken", "my car hit someone, bumper broken",
    "my car hit a scooter and the mirror is broken", "my car hit me and the mirror is broken", "my car hit a wall and my back is broken", "my scooter hit a wall and my hand is broken",
    "my car hit a wall, the mirror is broken and I am hurt", "my car hit a wall and the mirror is broken, nobody is hurt", "my scooter hit a wall, mirror broken, he is dizzy",
    "my car hit a wall, bumper broken and petrol is leaking", "my car hit a wall at high speed and the bumper is broken", "my car hit a dog, bumper broken", "my car is badly damaged",
    "my scooter fell and the mirror is broken", "bus hit a wall, mirror broken", "my car got hit and the mirror is broken", "my car hit and the mirror is broken",
    "my scooter hit a wall and the mirror is broken 🩸", "my car hit a child's cycle, mirror broken", "my car hit a wall and the mirror is broken xyz",
    "gaadi se takra gaya, sheesha toot gaya", "main gaadi se takra gaya, sheesha toot gaya", "meri car takra gayi, sheesha toot gaya", "meri car deewar se takra gayi, haath toot gaya",
    "meri car deewar se takra gayi, sheesha toot gaya, mujhe chot lagi", "meri car ne kisi ko takkar maari, bumper toot gaya", "scooter deewar se takra gaya, sheesha toot gaya, bachcha ro raha hai",
    "मेरी कार दीवार से टकरा गई, शीशा टूट गया, पैर में दर्द है", "गाड़ी से टकरा गया, शीशा टूट गया", "मेरी कार एक आदमी से टकरा गई, शीशा टूट गया",
]


@pytest.mark.parametrize("message", DOUBT)
def test_any_doubt_keeps_the_road_accident_guide(message):
    result, _ = ask(message)
    assert result.guide != "road_damage"
    assert "112" in result.steps[0]


def test_injury_after_damage_is_still_critical():
    assert ask("my scooter hit a wall and the mirror is broken and he is bleeding")[0].urgency == "critical"
    assert ask("my car hit a wall, bumper broken, there is smoke coming from the car")[0].urgency == "critical"


# ---------- 7: something stuck in a wound ----------


@pytest.mark.parametrize("message,guide", [
    ("glass is stuck inside my hand and it is bleeding", "medical_emergency"), ("bike accident, a metal rod is stuck in his leg, bleeding", None),
    ("bike accident, glass stuck in his arm and he is bleeding", "road_accident"), ("he stabbed me and the knife is stuck in my arm", "violence"),
    ("a nail is stuck in my foot", "medical_emergency"), ("there is a piece of glass in my leg", "medical_emergency"),
    ("kaanch haath mein phans gaya hai, khoon nikal raha hai", "medical_emergency"), ("pair mein keel ghus gayi", "medical_emergency"), ("काँच हाथ में फँसा है, खून बह रहा है", "medical_emergency"),
    ("एक्सीडेंट हुआ, लोहा पैर में घुस गया है", "road_accident"),
])
def test_stuck_object_is_critical_and_nobody_presses_on_it(message, guide):
    result, requests = ask(message)
    stuck = core.STUCK_STEP[result.language]
    assert result.urgency == "critical" and "112" in result.steps[0] and requests == []
    # A medical guide is in the words for the user, for someone else, or for both.
    assert guide is None or result.guide == guide or (guide == "medical_emergency" and result.guide in core.MEDICAL_REPLY.values())
    assert result.steps.count(stuck) == 1 and result.source == "https://www.nhs.uk/conditions/cuts-and-grazes/"
    for old in core.PRESS_STEPS[result.language]:
        assert old not in result.steps
    assert result.reply != REPLIES["road_accident"][result.language].text  # It says "firm pressure".


@pytest.mark.parametrize("message", ["he is stuck inside the car and bleeding", "car ke andar phansa hai aur khoon beh raha hai", "I am bleeding inside my house", "वह गाड़ी में फँसा है और खून बह रहा है"])
def test_a_person_stuck_in_a_place_keeps_the_press_step(message):
    result, _ = ask(message)
    assert core.PRESS_FIRMLY[result.language] in result.steps
    assert core.STUCK_STEP[result.language] not in result.steps


def test_ai_found_bleeding_with_something_stuck_uses_the_same_step():
    result, _ = ask("sariya phansa hua hai", danger_signs=["bleeding"], incident_type="medical_emergency")
    assert core.STUCK_STEP["hinglish"] in result.steps


@pytest.mark.parametrize("incident", ["road_accident", "violence"])
def test_ai_never_rewords_a_press_step_when_something_is_stuck(incident):
    ai = FakeAI(incident=incident)
    result = asyncio.run(core.answer("kuch phansa hua hai wahan", ai))
    assert ai.calls == ["understand"] and core.STUCK_STEP["hinglish"] in result.steps


# ---------- 8: calm words for a small cut ----------


@pytest.mark.parametrize("message", [
    "I cut my finger with broken glass, it is bleeding and I feel sleepy", "cut my finger on a syringe, bleeding", "cut my finger, bleeding, it smells", "I cut my finger with broken glass 😭🩸",
    "I cut my finger, it is bleeding and it has glass", "my finger is cut, bleeding, there is glass", "i cut his finger with a kitchen knife", "cut her hand with a kitchen knife while cooking",
    "I cut my finger, bleeding zzz", "ungli kat gayi, khoon aa raha hai, neela pad gaya", "ungli kat gayi khoon hai, ungli mein kaanch hai", "उंगली कट गई, खून आ रहा है, नीली पड़ गई", "scratch on my hand and it is purple",
])
def test_an_unknown_word_keeps_a_cut_critical(message):
    result, requests = ask(message)
    assert result.urgency == "critical" and "112" in result.steps[0] and requests == []


def test_my_son_cut_his_finger_is_small():
    assert ask("My son cut his finger with broken glass, it is bleeding a little")[0].guide == "minor_cut"


# ---------- 9: reason codes ----------


class Failing(FakeAI):
    def __init__(self, error, **kwargs):
        super().__init__(**kwargs)
        self.error = error

    async def understand(self, text):
        raise self.error


def rate_limit_error():
    error = RuntimeError("PRIVATE-WORDS")
    error.status_code = 429
    return error


@pytest.mark.parametrize("ai,code", [
    (Failing(ConnectionError("PRIVATE-WORDS")), "ai_error"), (Failing(TimeoutError("PRIVATE-WORDS")), "ai_error"), (Failing(LimitReached("PRIVATE-WORDS")), "rate_limit"),
    (Failing(rate_limit_error()), "rate_limit"), (Failing(DailyLimit("PRIVATE-WORDS")), "daily_limit"), (FakeAI(fail_at="write"), "ai_error"), (FakeAI(fail_at="is_safe"), "ai_error"),
    (FakeAI(draft=core.Draft(steps=["PRIVATE-WORDS call 99999"])), "code_check"), (FakeAI(safe=False), "second_ai"),
])
def test_fallback_logs_only_a_reason_code(ai, code, caplog):
    caplog.set_level(logging.DEBUG)
    result = asyncio.run(core.answer("PRIVATE-WORDS I shared my OTP", ai))
    assert result.checked_by == "fixed_steps"
    ours = [r for r in caplog.records if r.name == "verisahay"]
    assert [r.getMessage() for r in ours] == [code]
    assert all(not r.exc_info and not r.args for r in ours) and "PRIVATE" not in caplog.text


@pytest.mark.parametrize("message,ai", [("I shared my OTP", FakeAI()), ("he is not breathing", FakeAI()), ("I shared my OTP", None), ("a man is threatening me", FakeAI(incident="violence"))])
def test_nothing_is_logged_when_it_is_not_a_fallback(message, ai, caplog):
    asyncio.run(core.answer(message, ai))
    assert not [r for r in caplog.records if r.name == "verisahay"]


# ---------- 10: translations ----------


def test_new_text_has_the_right_language_and_numbers():
    texts = [core.STUCK_STEP, core.ON_PHONE_WITH_112]
    for index in range(3):
        texts.append({language: REPLIES["road_damage"][language].steps[index] for language in LANGUAGES})
    texts += [{language: getattr(REPLIES["road_damage"][language], part) for language in LANGUAGES} for part in ("text", "question")]
    for by_language in texts:
        for language in LANGUAGES:
            assert core.detect_language(by_language[language]) == language, by_language[language]
            assert core._numbers(by_language[language]) == core._numbers(by_language["english"])
            assert not re.search(r"\b(?:tum|tu|tumhara)\b|तुम|\bतू\b", by_language[language])


# ---------- 1 to 4: wording and page ----------


def test_old_wording_is_gone_everywhere():
    old = ["student " + "demo", "enter the demo " + "code", "proto" + "type", "test " + "version", "टेस्ट " + "वर्ज़न", "your-" + "service", "nothing is " + "deployed", "not " + "deployed"]
    files = [p for folder in ("app", "docs", "scripts", "tests") for p in (ROOT / folder).rglob("*") if p.suffix in (".py", ".md", ".html", ".js", ".css", ".json")]
    files += [ROOT / name for name in ("README.md", "CLAUDE.md", "bob.py", "run.py", "render.yaml", ".env.example")]
    for path in files:
        text = path.read_text(encoding="utf-8").lower()
        assert not [words for words in old if words in text], path


def page():
    from fastapi.testclient import TestClient

    from app.main import create_app

    return TestClient(create_app(None)).get("/").text


def test_the_112_line_is_in_the_chat_header_and_the_footer_only():
    html = page()
    header = re.search(r"<header>.*?</header>", html, re.S)[0]
    footer = re.search(r"<footer>.*?</footer>", html, re.S)[0]
    assert html.count(FIRST_112) == 2 and FIRST_112 in header and FIRST_112 in footer
    assert "Enter your access code" in html


def test_footer_helplines_come_from_contacts():
    footer = re.search(r"<footer>.*?</footer>", page(), re.S)[0]
    assert "VeriSahay" in footer
    assert re.findall(r'href="tel:(\d+)"', footer) == ["112", "1930", "181", "1098"]
    import html as html_module

    for contact in (EMERGENCY, CYBER_FRAUD, WOMEN, CHILD):
        assert html_module.escape(contact.name) in footer
    raw = (ROOT / "app/web/index.html").read_text(encoding="utf-8")
    assert "1930" not in raw and "1098" not in raw


def test_call_now_is_used_when_the_road_text_would_say_press():
    assert ask("bike accident, glass stuck in his arm and he is bleeding")[0].reply == CALL_NOW["english"]


def test_page_has_four_safe_examples():
    script = (ROOT / "app/web/app.js").read_text(encoding="utf-8")
    examples = json.loads(re.search(r"const EXAMPLES = (\[.*?),?\s*\];", script, re.S)[1].rstrip(", \n") + "]")
    assert len(examples) == 4
    guides = {asyncio.run(core.answer(text, None)).guide for text in examples}
    assert guides == {"cyber_fraud", "road_damage", "medical_emergency", "minor_cut"}


def test_desktop_bob_has_the_new_line():
    source = (ROOT / "bob.py").read_text(encoding="utf-8")
    assert FIRST_112 in source


NOTICES = {
    "english": "This app has not called the police or an ambulance. The steps are not medically reviewed.",
    "hindi": "इस ऐप ने पुलिस या एम्बुलेंस को कॉल नहीं किया है। इन कदमों की मेडिकल जाँच नहीं हुई है।",
    "hinglish": "Is app ne police ya ambulance ko call nahin kiya hai. In steps ki medical jaanch nahin hui hai.",
}


def test_notice_in_three_languages():
    from app.replies import NOTICE

    assert NOTICE == NOTICES
    assert ask("he is not breathing")[0].notice == NOTICES["english"]


def test_docs_have_the_live_address_and_no_broken_links():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "https://verisahay.onrender.com" in readme[:1500]
    assert "https://verisahay.onrender.com/mcp" in readme and "about a minute" in readme and "shared separately" in readme
    assert "No doctor, lawyer or language expert" in readme and "not ready for use in real emergencies" in readme
    headings = {re.sub(r"[^a-z0-9 -]", "", h.lower()).replace(" ", "-") for h in re.findall(r"^## (.+)$", readme, re.M)}
    for path in (ROOT / "README.md", *(ROOT / "docs").glob("*.md")):
        for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            if link.startswith("#"):
                assert link[1:] in headings, link
            elif not link.startswith("http"):
                assert (path.parent / link).exists(), f"{path.name}: {link}"


def test_no_file_calls_the_steps_checked_by_experts():
    for path in (ROOT / "README.md", *(ROOT / "docs").glob("*.md"), ROOT / "app/web/index.html", ROOT / "app/mcp_server.py", ROOT / "bob.py"):
        assert "veri" + "fied" not in path.read_text(encoding="utf-8").lower(), path
