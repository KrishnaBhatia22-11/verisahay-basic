"""Rules for the page animations. The browser checks are in docs/TEST_RESULTS.md."""

import re
from pathlib import Path

import pytest

from app.contacts import ALL_CONTACTS
from app.main import build_page

WEB = Path(__file__).resolve().parent.parent / "app" / "web"
STYLE = (WEB / "style.css").read_text(encoding="utf-8")
SCRIPT = (WEB / "app.js").read_text(encoding="utf-8")


def block(start):
    """The text inside the braces that follow start."""
    begin = STYLE.index("{", STYLE.index(start)) + 1
    depth, end = 1, begin
    while depth:
        depth += {"{": 1, "}": -1}.get(STYLE[end], 0)
        end += 1
    return STYLE[begin : end - 1]


MOTION = block("@media (prefers-reduced-motion: no-preference)")


def test_only_transform_and_opacity_are_animated():
    frames = re.findall(r"@keyframes [\w-]+ \{((?:[^{}]*\{[^{}]*\})*)\s*\}", STYLE)
    assert len(frames) >= 10
    for frame in frames:
        assert set(re.findall(r"([\w-]+)\s*:", re.sub(r"[\d.%, a-z]*\{", " ", frame))) <= {"transform", "opacity"}, frame
    for value in re.findall(r"transition:\s*([^;]+);", STYLE):
        for part in value.split(","):
            assert part.split()[0] in ("transform", "opacity", "none"), value


def test_everything_that_moves_is_off_with_reduced_motion():
    outside = STYLE.replace(MOTION, "")
    moving = re.findall(r"animation(?:-name)?:\s*([^;]+);", outside) + re.findall(r"transition:\s*([^;]+);", outside)
    assert all(value.startswith("none") for value in moving), moving
    assert "prefers-reduced-motion" in SCRIPT


def test_critical_answers_stop_all_motion():
    assert re.search(r"\.still \*[^{]*\{[^}]*animation: none !important;[^}]*transition: none !important;", STYLE)
    assert 'classList.toggle("still", critical)' in SCRIPT


def test_the_112_buttons_never_move():
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", STYLE):
        if re.search(r"\.call-(?:bar|button|112)", selector):
            assert not re.search(r"\b(?:transform|animation|transition|opacity|visibility)\b", body), selector


def test_nothing_is_hidden_unless_the_script_runs():
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", STYLE.split("@keyframes")[0]):
        if "opacity: 0" in body:
            assert ".soon" in selector or ".closed-door" in selector or ".rings" in selector or selector.strip().endswith(".sheet"), selector
    assert "setTimeout" in SCRIPT and ".soon" in STYLE


def test_page_is_small_and_uses_no_library():
    page = build_page().encode()
    fonts = sum(p.stat().st_size for p in (WEB / "fonts").glob("*.woff2"))
    art = sum((WEB / f).stat().st_size for f in set(re.findall(r"/static/(art/[\w-]+\.svg)", page.decode())))
    assert len(page) + len(STYLE.encode()) + len(SCRIPT.encode()) + fonts + art < 500_000
    assert "import " not in SCRIPT and "Audio" not in SCRIPT


def test_page_still_has_no_inline_code():
    page = build_page()
    assert not re.search(r"\sstyle=|\son\w+=|<style|<script(?![^>]*src=)", page)
    ids = re.findall(r'\sid="([^"]+)"', page)
    assert len(ids) == len(set(ids))


def test_bob_has_five_lines_with_approved_numbers():
    lines = re.search(r'data-lines="([^"]+)"', build_page())[1].split("|")
    assert len(lines) == 5 and "Save 1930 for cyber fraud!" in lines
    numbers = set(re.findall(r"\d+", " ".join(lines)))
    assert numbers <= {contact.number for contact in ALL_CONTACTS}
    raw = re.search(r'data-lines="([^"]+)"', (WEB / "index.html").read_text(encoding="utf-8"))[1]
    assert not re.search(r"\d", raw)


@pytest.mark.parametrize("name,part", [("road", "arrive"), ("medical", "ring"), ("violence", "closed-door"), ("home", "greet"), ("cyber", "shackle")])
def test_each_picture_has_its_own_action(name, part):
    drawing = (WEB / "art" / f"{name}.svg").read_text(encoding="utf-8")
    assert f'class="{part}"' in drawing and f".{part}" in MOTION


def test_steps_appear_within_600_ms():
    seconds = [float(x) for x in re.findall(r"\.steps li[^{]*\{[^}]*animation-delay: ([\d.]+)s", MOTION)]
    length = float(re.search(r"\.steps li \{[^}]*animation: [\w-]+ ([\d.]+)s", MOTION)[1])
    assert seconds and max(seconds) + length <= 0.6
