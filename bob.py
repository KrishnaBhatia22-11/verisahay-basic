"""Bob: the floating robot and his chat window.

Bob never reads the screen, microphone or files. He only sends what the user types.
"""

import threading
from collections.abc import Callable
from functools import cache
from pathlib import Path

import httpx2
from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QFontDatabase, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

from app import core

Ask = Callable[[str], core.ChatResult]

BOB_SIZE = 84
CHAT_WIDTH, CHAT_HEIGHT = 420, 620
MARGIN = 24
WEB = Path(__file__).parent / "app" / "web"
FLOATING = (
    Qt.WindowType.FramelessWindowHint
    | Qt.WindowType.WindowStaysOnTopHint
    | Qt.WindowType.Tool
)
WELCOME = (
    "Hi, I am Bob. Tell me what happened, in English, Hindi or Hinglish.\n"
    "नमस्ते, मैं बॉब हूँ। बताइए, क्या हुआ?"
)

STYLE = """
#chat { background: #fff8e7; border: 4px solid #1a1a1a; }
QLabel { color: #1a1a1a; }
#header { background: #6ec6f0; border-bottom: 3px solid #1a1a1a; }
#title { font-size: 21px; font-weight: 800; }
#hide, #send { background: #ffffff; color: #1a1a1a; border: 3px solid #1a1a1a; border-radius: 6px; padding: 4px 14px; font-weight: 800; }
#hide:hover, #send:hover { background: #c9ecfb; }
#emergency { background: #c62828; color: white; font-size: 16px; font-weight: 800; padding: 4px; }
#first112 { font-size: 13px; font-weight: 700; }
#scroll, #messages { background: #fff8e7; border: none; }
#chat[calm="true"], #chat[calm="true"] #header, #chat[calm="true"] #scroll, #chat[calm="true"] #messages { background: white; }
#user, #bob { background: white; border: 3px solid #1a1a1a; border-radius: 15px; }
#user { background: #d3ecc0; }
#critical { background: white; border: none; }
#number { background: #ffd23f; border: 3px solid #1a1a1a; border-radius: 16px; font-size: 17px; font-weight: 800; }
#critical #number { background: white; }
#step { font-size: 17px; }
#critical #reply { font-size: 17px; font-weight: 700; }
#card { background: #fff8e7; border: 3px solid #1a1a1a; border-radius: 7px; }
#critical #card { background: white; border: none; }
#contact { background: #ffd23f; border: 3px solid #1a1a1a; border-radius: 6px; }
#critical #contact { background: white; }
#contact #tel { font-size: 23px; font-weight: 800; }
#contact #tel_name { font-size: 15px; font-weight: 700; }
#critical #contact[main="true"], #contact[main="true"] { background: #c62828; }
#contact[main="true"] QLabel { color: white; }
#question, #checking { font-weight: 700; }
#two_layers, #fixed_steps, #notice { font-size: 13px; font-weight: 600; }
#bottom { background: white; border-top: 3px solid #1a1a1a; }
QLineEdit { background: white; color: #1a1a1a; border: 3px solid #1a1a1a; border-radius: 6px; padding: 5px 8px; }
QLineEdit:focus { border-color: #0b4f9e; }
#send { background: #ffd23f; padding: 6px 16px; }
#send:disabled { background: #e3ddcd; }
"""


def api_ask(base_url: str) -> Ask:
    """Return a function that sends one message to the local API."""

    def ask(message: str) -> core.ChatResult:
        # trust_env=False: a system proxy must never see a local message.
        with httpx2.Client(trust_env=False, timeout=30) as client:
            response = client.post(f"{base_url}/v1/chat", json={"message": message})
            response.raise_for_status()
            return core.ChatResult.model_validate(response.json())

    return ask


@cache
def face(mood: str) -> QSvgRenderer:
    """Bob's face, the same drawing as on the web page."""
    return QSvgRenderer(str(WEB / "art" / f"bob-{mood}.svg"))


class Tail(QWidget):
    """The small tail under a speech bubble."""

    def __init__(self, colour: str, right: bool) -> None:
        super().__init__()
        self._colour, self._right = colour, right
        self.setFixedHeight(13)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        x = self.width() - 44 if self._right else 24
        tip = x + 18 if self._right else x
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self._colour))
        painter.drawPolygon(QPolygonF([QPointF(x, 0), QPointF(tip, 11), QPointF(x + 18, 0)]))
        painter.setPen(QPen(QColor("#1a1a1a"), 3))
        painter.drawPolyline(QPolygonF([QPointF(x, 0), QPointF(tip, 11), QPointF(x + 18, 0)]))


def label(text: str, name: str = "") -> QLabel:
    # Plain text, so a message can never act as HTML.
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    widget.setObjectName(name)
    return widget


class ChatWindow(QWidget):
    answered = Signal(int, object)

    def __init__(self, ask: Ask) -> None:
        super().__init__(None, FLOATING)
        self._ask = ask
        self._request = 0  # An answer with an old number is thrown away.
        self.busy = False
        self.setObjectName("chat")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setWindowTitle("Bob - VeriSahay")
        self.setFixedSize(CHAT_WIDTH, CHAT_HEIGHT)
        self.setStyleSheet(STYLE)

        header = QFrame(objectName="header")
        row = QHBoxLayout(header)
        row.setContentsMargins(12, 5, 10, 5)
        hide = QPushButton("Hide", objectName="hide")
        hide.clicked.connect(self.hide_and_clear)
        self.face = QLabel()
        self.face.setFixedSize(48, 48)
        self.set_mood("listening")
        row.addWidget(self.face)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(label("Bob", "title"))
        names.addWidget(label("In a real emergency, call 112 first. Bob can't call for you.", "first112"))
        row.addLayout(names, 1)
        row.addWidget(hide)

        emergency = label("Emergency: call 112", "emergency")
        emergency.setAlignment(Qt.AlignmentFlag.AlignCenter)

        messages = QWidget(objectName="messages")
        self.messages = QVBoxLayout(messages)
        self.messages.setContentsMargins(12, 12, 12, 12)
        self.messages.setSpacing(10)
        self.messages.addStretch()
        self.scroll = QScrollArea(objectName="scroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setWidget(messages)

        self.checking = label("Bob is checking...", "checking")
        self.checking.setContentsMargins(14, 2, 14, 4)
        self.checking.hide()

        bottom = QFrame(objectName="bottom")
        row = QHBoxLayout(bottom)
        row.setContentsMargins(10, 10, 10, 10)
        self.input = QLineEdit(placeholderText="Type what happened...", maxLength=2000)
        self.input.returnPressed.connect(self.send)
        self.send_button = QPushButton("Send", objectName="send")
        self.send_button.clicked.connect(self.send)
        row.addWidget(self.input, 1)
        row.addWidget(self.send_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(0)
        layout.addWidget(header)
        layout.addWidget(emergency)
        layout.addWidget(self.scroll, 1)
        layout.addWidget(self.checking)
        layout.addWidget(bottom)

        self.answered.connect(self._show_answer)
        self._add_bubble("bob", WELCOME)

    def send(self) -> None:
        message = self.input.text().strip()
        if not message or self.busy:
            return
        self.input.setText("")  # setText also clears the undo history.
        bubble = self._add_bubble("user", message)
        bar = self.scroll.verticalScrollBar()
        QTimer.singleShot(50, bubble, lambda: bar.setValue(bar.maximum()) if self.busy else None)
        self._set_calm(False)
        self.set_mood("checking")
        self._set_busy(True)
        self._request += 1
        # A daemon thread keeps the window moving and never delays Quit.
        threading.Thread(target=self._work, args=(self._request, message), daemon=True).start()

    def _work(self, request: int, message: str) -> None:
        try:
            result = self._ask(message)
        except Exception:
            # The local API failed, so use the same fixed steps directly.
            result = core.rule_answer(message) or core.fixed_answer(message)
        try:
            self.answered.emit(request, result)
        except RuntimeError:
            pass  # Bob was closed while waiting.

    def _show_answer(self, request: int, result: core.ChatResult) -> None:
        if request != self._request:
            return
        self._set_busy(False)
        # A critical or an emotional support answer has no decoration: only the steps and the contacts.
        critical = result.urgency == "critical" or result.guide.startswith("emotional_support")
        self.set_mood("reassuring")
        self._set_calm(critical)
        bubble = self._add_bubble("critical" if critical else "bob", result.reply)
        box = bubble.layout()
        for number, step in enumerate(result.steps, 1):
            card = QFrame(objectName="card")
            row = QHBoxLayout(card)
            row.setContentsMargins(*((0, 0, 0, 0) if critical else (8, 6, 8, 6)))
            row.setSpacing(8)
            badge = label(str(number), "number")
            badge.setFixedSize(32, 32)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            row.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
            row.addWidget(label(step, "step"), 1)
            box.addWidget(card)
        for contact in result.contacts:
            button = QFrame(objectName="contact")
            button.setProperty("main", contact.number == "112")
            row = QHBoxLayout(button)
            row.setContentsMargins(12, 4, 12, 4)
            number = label(contact.number, "tel")
            number.setMinimumWidth(66)
            row.addWidget(number)
            row.addWidget(label(contact.name, "tel_name"), 1)
            box.addWidget(button)
        if result.next_question and not critical:
            box.addWidget(label(result.next_question, "question"))
        checked = "Checked by two layers" if result.checked_by == "two_layers" else "Fixed safe steps"
        if not critical:
            box.addWidget(label(checked, result.checked_by))
        box.addWidget(label(result.notice, "notice"))
        # After the layout has its new size, show the start of the answer.
        QTimer.singleShot(50, bubble, lambda: self.scroll.verticalScrollBar().setValue(max(0, bubble.parentWidget().y() - 10)))
        self.input.setFocus()

    def _add_bubble(self, kind: str, text: str) -> QFrame:
        bubble = QFrame(objectName=kind)
        box = QVBoxLayout(bubble)
        box.setContentsMargins(12, 10, 12, 10)
        box.setSpacing(8)
        box.addWidget(label(text, "reply"))
        holder = QWidget()
        column = QVBoxLayout(holder)
        column.setSpacing(0)
        column.setContentsMargins(50 if kind == "user" else 0, 0, 20 if kind == "bob" else 0, 0)
        column.addWidget(bubble)
        if kind != "critical":
            column.addSpacing(-3)  # The tail covers the border of the bubble.
            column.addWidget(Tail("#d3ecc0" if kind == "user" else "#ffffff", kind == "user"))
        self.messages.insertWidget(self.messages.count() - 1, holder)
        return bubble

    def _set_calm(self, calm: bool) -> None:
        self.face.setVisible(not calm)
        for index in range(self.messages.count() - 1):
            self.messages.itemAt(index).widget().setVisible(not calm)
        self.setProperty("calm", calm)
        self.setStyleSheet(STYLE)  # Applies the rules for the new property.

    def set_mood(self, mood: str) -> None:
        self.mood = mood
        ratio = self.devicePixelRatioF()
        picture = QPixmap(round(48 * ratio), round(48 * ratio))
        picture.fill(Qt.GlobalColor.transparent)
        painter = QPainter(picture)
        face(mood).render(painter)
        painter.end()
        picture.setDevicePixelRatio(ratio)
        self.face.setPixmap(picture)

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        self.send_button.setDisabled(busy)
        self.checking.setVisible(busy)

    def hide_and_clear(self) -> None:
        self.hide()
        self._request += 1
        self._set_busy(False)
        self.input.setText("")
        while self.messages.count() > 1:
            widget = self.messages.takeAt(0).widget()
            widget.setParent(None)
            widget.deleteLater()
        self._set_calm(False)
        self.set_mood("listening")
        self._add_bubble("bob", WELCOME)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide_and_clear()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event) -> None:  # Alt+F4 also only hides the chat.
        self.hide_and_clear()
        event.accept()  # Ignoring it would also cancel Quit.


class Bob(QWidget):
    """The round robot that floats above other windows."""

    def __init__(self, ask: Ask) -> None:
        super().__init__(None, FLOATING)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(BOB_SIZE, BOB_SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setWindowTitle("Bob")
        self.setToolTip("Bob: click for help, drag to move")
        self.chat = ChatWindow(ask)
        self._press: QPoint | None = None
        self._start = QPoint()
        self._dragged = False

        self.menu = QMenu(self)
        self.menu.addAction(QAction("Open", self, triggered=self.open_chat))
        self.menu.addAction(QAction("Quit", self, triggered=QApplication.quit))

        area = QApplication.primaryScreen().availableGeometry()
        self.move(area.right() - BOB_SIZE - MARGIN, area.bottom() - BOB_SIZE - MARGIN)

    def open_chat(self) -> None:
        area = self.screen().availableGeometry()
        x = self.geometry().right() - CHAT_WIDTH
        y = self.y() - CHAT_HEIGHT - 10
        if y < area.top():  # No room above, so go beside Bob.
            y = self.geometry().bottom() - CHAT_HEIGHT
            x = self.x() - CHAT_WIDTH - 10
            if x < area.left():
                x = self.geometry().right() + 10
        self.chat.move(
            max(area.left(), min(x, area.right() - CHAT_WIDTH)),
            max(area.top(), min(y, area.bottom() - CHAT_HEIGHT)),
        )
        self.chat.show()
        self.chat.raise_()
        self.chat.activateWindow()
        self.chat.input.setFocus()

    def toggle_chat(self) -> None:
        if self.chat.isVisible():
            self.chat.hide_and_clear()
        else:
            self.open_chat()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press = event.globalPosition().toPoint()
            self._start = self.pos()
            self._dragged = False

    def mouseMoveEvent(self, event) -> None:
        if self._press is None:
            return
        moved = event.globalPosition().toPoint() - self._press
        if self._dragged or moved.manhattanLength() >= QApplication.startDragDistance():
            self._dragged = True
            self.move(self._start + moved)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._press is not None:
            self._press = None
            if not self._dragged:
                self.toggle_chat()

    def contextMenuEvent(self, event) -> None:
        self.menu.popup(event.globalPos())

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        face("happy").render(painter, QRectF(self.rect()))


def create_app() -> QApplication:
    app = QApplication.instance() or QApplication(["Bob"])
    app.setQuitOnLastWindowClosed(False)
    font = QFont()
    QFontDatabase.addApplicationFont(str(WEB / "fonts" / "Baloo2-Variable.ttf"))
    font.setFamilies(["Baloo 2", "Segoe UI", "Nirmala UI"])
    font.setPixelSize(15)
    font.setWeight(QFont.Weight.Medium)
    app.setFont(font)
    return app


def run_bob(base_url: str) -> int:
    app = create_app()
    bob = Bob(api_ask(base_url))
    bob.show()
    return app.exec()
