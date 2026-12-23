"""Rules for the phone version of the web page. The sizes were measured in a browser, not here."""

import re
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "app" / "web"
HTML = (WEB / "index.html").read_text(encoding="utf-8")
STYLE = (WEB / "style.css").read_text(encoding="utf-8")
SCRIPT = (WEB / "app.js").read_text(encoding="utf-8")
FULL = "(max-width: 560px), (max-height: 500px) and (pointer: coarse)"


def braces(text, start):
    """The text inside the braces that follow start."""
    assert text.count(start) == 1, start
    begin = text.index("{", text.index(start)) + 1
    depth, end = 1, begin
    while depth:
        depth += {"{": 1, "}": -1}.get(text[end], 0)
        end += 1
    return text[begin : end - 1]


PHONE = braces(STYLE, f"@media {FULL}")
LOW = braces(STYLE, "@container chat (max-height: 500px)")


def test_keyboard_makes_the_page_smaller_and_the_notch_is_used():
    viewport = re.search(r'<meta name="viewport" content="([^"]+)"', HTML)[1]
    assert "interactive-widget=resizes-content" in viewport and "viewport-fit=cover" in viewport
    assert "maximum-scale" not in viewport and "user-scalable" not in viewport  # Zoom stays possible.


def test_chat_follows_the_visible_part_only_while_it_is_open():
    assert "height: var(--view-height, 100dvh)" in PHONE and "var(--view-top, 0)" in PHONE
    follow = braces(SCRIPT, "function followView(on)")
    assert "if (!view) return;" in follow and "removeEventListener" in follow
    for event in ('"resize"', '"scroll"'):
        assert f"view[change]({event}, fitChat)" in follow
    assert "followView(true)" in braces(SCRIPT, "async function openChat(topic)")
    assert "followView(false)" in braces(SCRIPT, "function hideChat()")


def test_script_and_style_use_the_same_rule_for_a_full_screen_chat():
    assert f'const full = matchMedia("{FULL}");' in SCRIPT


def test_a_touch_screen_never_gets_focus_in_a_text_box():
    boxes = re.findall(r'^.*\$\("(?:code|message)"\)\)?\.focus\(.*$', SCRIPT, re.M)
    assert len(boxes) == 3
    for line in boxes:
        assert "!touch.matches" in line or "(pointer: fine)" in line or line.strip().startswith("else (locked")
    assert "if (touch.matches) focusName();\n  else (locked" in SCRIPT.replace("\r\n", "\n")
    assert "if (touch.matches) focusName();" in braces(SCRIPT, "async function sendMessage(message)")
    assert re.search(r'<h2 id="chat-name" tabindex="-1">Bob</h2>', HTML)


def test_low_screens_have_one_row_and_keep_the_sentence():
    assert "display: contents" in LOW and "min-height: 44px" in LOW
    sentence = braces(LOW, "#chat .first-112")
    assert "flex: 1 0 100%" in sentence and "display: none" not in sentence


def test_header_grows_with_its_text_on_phones():
    assert "height: auto" in braces(PHONE, "#chat header")


def test_page_behind_the_chat_cannot_scroll_or_show():
    assert "overflow: hidden" in braces(PHONE, ".chat-open {")
    assert "visibility: hidden" in braces(PHONE, ".chat-open #page")
    assert "preventScroll: full.matches" in braces(SCRIPT, "function closeChat()")


def test_all_four_safe_sides_are_used():
    for side in ("top", "right", "bottom", "left"):
        assert f"--safe-{side}: env(safe-area-inset-{side}, 0px)" in STYLE
        assert f"var(--safe-{side})" in PHONE


def test_text_boxes_are_large_enough_to_stop_iphone_zoom():
    assert "font-size: 18px" in braces(STYLE, "\nbody {") and "button, input { font: inherit;" in STYLE
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", STYLE):
        if "input" in selector:
            assert "font-size" not in body


def test_back_step_has_no_text_and_no_address():
    assert re.findall(r"history\.(?:push|replace)State\(.*", SCRIPT) == ['history.pushState({ chat: true }, "");']
    assert "location" not in SCRIPT
    assert "removeBackStep()" in braces(SCRIPT, "function closeChat()")
    assert "touch.matches || full.matches" in braces(SCRIPT, "function addBackStep()")  # Laptops keep their history.
