"""Window tests. They run without showing anything on the screen."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import threading
import time

import pytest
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel

import bob as bob_module
import run
from app import core
from app.main import app as api

LEFT = Qt.MouseButton.LeftButton
CENTRE = QPoint(42, 42)


@pytest.fixture(scope="module")
def qt():
    return bob_module.create_app()


@pytest.fixture
def make_bob(qt):
    made = []

    def make(ask=core.fixed_answer):
        made.append(bob_module.Bob(ask))
        made[-1].show()
        return made[-1]

    yield make
    for bob in made:
        bob.chat.hide_and_clear()
        bob.hide()


def texts(chat):
    return [w.text() for w in chat.scroll.widget().findChildren(QLabel)]


def wait_for(condition, seconds=5):
    end = time.monotonic() + seconds
    while not condition() and time.monotonic() < end:
        QTest.qWait(10)
    assert condition()


def test_window_flags_and_position(make_bob, qt):
    bob = make_bob()
    for window in (bob, bob.chat):
        assert window.windowFlags() & Qt.WindowType.FramelessWindowHint
        assert window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
    area = qt.primaryScreen().availableGeometry()
    assert area.contains(bob.geometry())
    assert bob.x() > area.center().x() and bob.y() > area.center().y()


def test_click_opens_and_closes(make_bob):
    bob = make_bob()
    QTest.mouseClick(bob, LEFT, pos=CENTRE)
    assert bob.chat.isVisible()
    QTest.mouseClick(bob, LEFT, pos=CENTRE)
    assert not bob.chat.isVisible()


def test_drag_moves_bob_and_does_not_open_chat(make_bob):
    bob = make_bob()
    before = bob.pos()
    QTest.mousePress(bob, LEFT, pos=CENTRE)
    QTest.mouseMove(bob, CENTRE - QPoint(60, 60))
    QTest.mouseRelease(bob, LEFT, pos=CENTRE)
    assert bob.pos() != before
    assert not bob.chat.isVisible()


def test_quit_works_while_chat_is_open(make_bob, qt):
    bob = make_bob()
    bob.open_chat()
    state = {"timed_out": False}

    def give_up():
        state["timed_out"] = True
        qt.exit(1)

    guard = QTimer()
    guard.setSingleShot(True)
    guard.timeout.connect(give_up)
    guard.start(3000)
    QTimer.singleShot(50, bob.menu.actions()[1].trigger)
    qt.exec()
    guard.stop()
    assert not state["timed_out"]


def test_menu(make_bob):
    assert [a.text() for a in make_bob().menu.actions()] == ["Open", "Quit"]


def test_window_stays_alive_while_bob_checks(make_bob):
    release = threading.Event()

    def slow(message):
        release.wait(5)
        return core.fixed_answer(message)

    chat = make_bob(slow).chat
    chat.show()
    chat.input.setText("मेरे साथ ऑनलाइन फ्रॉड हुआ")
    start = time.monotonic()
    QTest.keyClick(chat.input, Qt.Key.Key_Return)
    assert time.monotonic() - start < 1  # send() did not wait for the answer
    assert chat.busy and chat.checking.isVisible() and not chat.send_button.isEnabled()
    release.set()
    wait_for(lambda: not chat.busy)
    shown = texts(chat)
    expected = core.fixed_answer("मेरे साथ ऑनलाइन फ्रॉड हुआ")
    assert set(expected.steps) <= set(shown)
    assert {expected.reply, expected.notice, "Fixed safe steps"} <= set(shown)
    assert any(text.startswith("1930") for text in shown)


def test_two_layer_label(make_bob):
    chat = make_bob(lambda m: core.fixed_answer(m).model_copy(update={"checked_by": "two_layers"})).chat
    chat.input.setText("fraud")
    chat.send()
    wait_for(lambda: not chat.busy)
    assert "Checked by two layers" in texts(chat)


@pytest.mark.parametrize("how", ["escape", "button"])
def test_hide_clears_chat_and_drops_late_answer(make_bob, how):
    release = threading.Event()

    def slow(message):
        release.wait(5)
        return core.fixed_answer(message)

    chat = make_bob(slow).chat
    chat.show()
    chat.input.setText("My private story about fraud")
    chat.send()
    if how == "escape":
        QTest.keyClick(chat.input, Qt.Key.Key_Escape)
    else:
        QTest.mouseClick(chat.findChild(bob_module.QPushButton, "hide"), LEFT)
    release.set()
    QTest.qWait(200)
    assert not chat.isVisible()
    assert texts(chat) == [bob_module.WELCOME]


def test_api_failure_still_shows_danger_steps(make_bob):
    def broken(message):
        raise ConnectionError

    chat = make_bob(broken).chat
    chat.input.setText("He is not breathing")
    chat.send()
    wait_for(lambda: not chat.busy)
    assert core.rule_answer("He is not breathing").steps[0] in texts(chat)


def test_run_starts_and_stops_the_api(monkeypatch):
    monkeypatch.setattr("app.main.create_ai", lambda: None)  # never use the real key in tests
    server, thread, url = run.start_api()
    try:
        assert url.startswith("http://127.0.0.1:")
        assert run.wait_until_healthy(url)
        result = bob_module.api_ask(url)("मेरे पति मुझे मारते हैं")
        assert (result.incident_type, result.language) == ("domestic_violence", "hindi")
    finally:
        run.stop_api(server, thread)
        api.state.ai = None
    assert not thread.is_alive()


def test_critical_answer_is_plain(make_bob):
    chat = make_bob().chat
    chat.show()
    assert chat.mood == "listening" and chat.face.isVisible()
    for message, plain in (("He is not breathing", True), ("I shared my OTP", False)):
        chat._show_answer(chat._request, core.rule_answer(message) or core.fixed_answer(message))
        result = core.rule_answer(message) or core.fixed_answer(message)
        assert chat.face.isVisible() is not plain
        assert (result.next_question in texts(chat)) is not plain
        assert set(result.steps) <= set(texts(chat))
    assert chat.mood == "reassuring"


def test_bob_uses_the_same_face_and_font_as_the_page(make_bob):
    bob = make_bob()
    assert bob_module.QFontDatabase.hasFamily("Baloo 2")
    assert all(bob_module.face(mood).isValid() for mood in ("happy", "listening", "checking", "reassuring"))
    assert bob.grab().toImage().pixelColor(42, 70).blue() > 150


def test_long_answer_is_shown_from_its_start(make_bob):
    chat = make_bob().chat
    chat.show()
    chat.input.setText("मेरे खाते से पैसे कट गए, मैंने OTP बता दिया")
    chat.send()
    wait_for(lambda: not chat.busy)
    QTest.qWait(200)
    answer = chat.messages.itemAt(chat.messages.count() - 2).widget()
    bar = chat.scroll.verticalScrollBar()
    assert bar.maximum() > 0 and bar.value() == min(answer.y() - 10, bar.maximum())
