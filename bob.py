"""Bob: the floating robot and his chat window.

Bob never reads the screen, microphone or files. He only sends what the user types.
"""

import threading
from collections.abc import Callable

import httpx2
from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

from app import core

Ask = Callable[[str], core.ChatResult]

BOB_SIZE = 84
CHAT_WIDTH, CHAT_HEIGHT = 380, 560
MARGIN = 24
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
#chat { background: #f6f8fb; border: 1px solid #cfd8e3; }
QLabel { color: #1c2733; }
#header { background: #14507a; }
#title { color: white; font-size: 17px; font-weight: 700; }
#hide { color: white; background: transparent; border: 1px solid #7fa8c4; border-radius: 6px; padding: 4px 12px; }
#hide:hover { background: #1f6a9e; }
#emergency { background: #c62828; color: white; font-weight: 700; padding: 7px; }
#scroll, #messages { background: #f6f8fb; border: none; }
#user { background: #14507a; border-radius: 12px; }
#user QLabel { color: white; }
#bob, #critical { background: white; border: 1px solid #dde4ec; border-radius: 12px; }
#critical { border: 2px solid #c62828; }
#number { background: #e3eef6; color: #14507a; border-radius: 11px; font-weight: 700; }
#contact { background: #eef5ee; border-radius: 8px; padding: 6px 8px; }
#question { font-weight: 600; }
#two_layers { color: #1b6e36; font-size: 11px; font-weight: 700; }
#fixed_steps { color: #7a4b00; font-size: 11px; font-weight: 700; }
#notice, #checking { color: #51606f; font-size: 11px; }
#bottom { background: white; border-top: 1px solid #dde4ec; }
QLineEdit { background: #f6f8fb; color: #1c2733; border: 1px solid #b8c4d0; border-radius: 8px; padding: 8px; }
QLineEdit:focus { border: 2px solid #14507a; padding: 7px; }
#send { background: #14507a; color: white; border: none; border-radius: 8px; padding: 9px 16px; font-weight: 700; }
#send:hover { background: #1f6a9e; }
#send:disabled { background: #9db3c3; }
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
        row.setContentsMargins(14, 9, 10, 9)
        hide = QPushButton("Hide", objectName="hide")
        hide.clicked.connect(self.hide_and_clear)
        row.addWidget(label("Bob", "title"), 1)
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
        layout.setContentsMargins(1, 1, 1, 1)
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
        self._add_bubble("user", message)
        self._set_busy(True)
        self._request += 1
        # A daemon thread keeps the window moving and never delays Quit.
        threading.Thread(target=self._work, args=(self._request, message), daemon=True).start()

    def _work(self, request: int, message: str) -> None:
        try:
            result = self._ask(message)
        except Exception:
            # The local API failed, so use the same fixed steps directly.
            result = core.danger_answer(message) or core.fixed_answer(message)
        try:
            self.answered.emit(request, result)
        except RuntimeError:
            pass  # Bob was closed while waiting.

    def _show_answer(self, request: int, result: core.ChatResult) -> None:
        if request != self._request:
            return
        self._set_busy(False)
        bubble = self._add_bubble("critical" if result.urgency == "critical" else "bob", result.reply)
        box = bubble.layout()
        for number, step in enumerate(result.steps, 1):
            row = QHBoxLayout()
            row.setSpacing(8)
            badge = label(str(number), "number")
            badge.setFixedSize(22, 22)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            row.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
            row.addWidget(label(step), 1)
            box.addLayout(row)
        for contact in result.contacts:
            box.addWidget(label(f"{contact.number}  -  {contact.name}: {contact.use_for}", "contact"))
        if result.next_question:
            box.addWidget(label(result.next_question, "question"))
        checked = "Checked by two layers" if result.checked_by == "two_layers" else "Fixed safe steps"
        box.addWidget(label(checked, result.checked_by))
        box.addWidget(label(result.notice, "notice"))
        # After the layout has its new size, show the start of the answer.
        QTimer.singleShot(50, bubble, lambda: self.scroll.verticalScrollBar().setValue(max(0, bubble.y() - 10)))
        self.input.setFocus()

    def _add_bubble(self, kind: str, text: str) -> QFrame:
        bubble = QFrame(objectName=kind)
        box = QVBoxLayout(bubble)
        box.setContentsMargins(12, 10, 12, 10)
        box.setSpacing(8)
        box.addWidget(label(text))
        row = QHBoxLayout()
        if kind == "user":
            row.addSpacing(60)
        row.addWidget(bubble)
        holder = QWidget()
        holder.setLayout(row)
        row.setContentsMargins(0, 0, 0, 0)
        self.messages.insertWidget(self.messages.count() - 1, holder)
        bar = self.scroll.verticalScrollBar()
        QTimer.singleShot(50, bubble, lambda: bar.setValue(bar.maximum()))
        return bubble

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
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        # Antenna
        p.setPen(QPen(QColor("#14507a"), 3))
        p.drawLine(QPointF(42, 14), QPointF(42, 8))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#ff8a3d"))
        p.drawEllipse(QPointF(42, 7), 5, 5)
        # Ears
        p.setBrush(QColor("#14507a"))
        p.drawRoundedRect(QRectF(3, 37, 10, 20), 5, 5)
        p.drawRoundedRect(QRectF(71, 37, 10, 20), 5, 5)
        # Round head
        body = QLinearGradient(0, 12, 0, 80)
        body.setColorAt(0, QColor("#3fa7dc"))
        body.setColorAt(1, QColor("#1b6fa8"))
        p.setBrush(body)
        p.setPen(QPen(QColor("white"), 2))
        p.drawEllipse(QPointF(42, 47), 33, 33)
        # Face
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#0f2b40"))
        p.drawRoundedRect(QRectF(18, 32, 48, 31), 15, 15)
        p.setBrush(QColor("#8ff0ff"))
        p.drawEllipse(QPointF(32, 44), 4.5, 5.5)
        p.drawEllipse(QPointF(52, 44), 4.5, 5.5)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#8ff0ff"), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(35, 46, 14, 11), 200 * 16, 140 * 16)


def create_app() -> QApplication:
    app = QApplication.instance() or QApplication(["Bob"])
    app.setQuitOnLastWindowClosed(False)
    font = QFont()
    # Nirmala UI is the Windows font for Hindi.
    font.setFamilies(["Segoe UI", "Nirmala UI"])
    font.setPixelSize(13)
    app.setFont(font)
    return app


def run_bob(base_url: str) -> int:
    app = create_app()
    bob = Bob(api_ask(base_url))
    bob.show()
    return app.exec()
