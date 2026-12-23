"""Public mode: who may chat and how often. Never logs keys, codes or messages.

Counts are kept in memory, so the server must run as one instance. They restart with the server.
"""

import hashlib
import hmac
import secrets
import time
from collections import deque
from collections.abc import Callable, Mapping

from app.core import AI, Draft, Understanding
from app.contacts import Language
from app.replies import Reply

COOKIE_NAME = "verisahay_session"
COOKIE_SECONDS = 12 * 3600
MIN_LENGTH = {"API_KEY": 24, "DEMO_CODE": 8, "COOKIE_SECRET": 32}

MESSAGES_PER_MINUTE = 10
AI_ANSWERS_PER_DAY = 40
WRONG_CODE_SECONDS = 15 * 60
WRONG_CODES_PER_ADDRESS = 5
# An address can be faked, so there is also a limit for everyone together.
WRONG_CODES_IN_TOTAL = 50
MAX_TRACKED = 5000


class PublicModeError(RuntimeError):
    """The server must not start."""


class DailyLimit(Exception):
    """No AI answers are left today."""

    reason_code = "daily_limit"


class Window:
    """Counts events for each client in a sliding time window."""

    def __init__(self, limit: int, seconds: int, clock: Callable[[], float]) -> None:
        self._limit, self._seconds, self._clock = limit, seconds, clock
        self._events: dict[str, deque[float]] = {}

    def wait(self, client: str) -> int:
        """Seconds until this client may try again. 0 means now."""
        events = self._events.get(client)
        if events is None:
            return 0
        oldest_allowed = self._clock() - self._seconds
        while events and events[0] <= oldest_allowed:
            events.popleft()
        if not events:
            del self._events[client]
            return 0
        if len(events) < self._limit:
            return 0
        return max(1, int(events[0] - oldest_allowed) + 1)

    def add(self, client: str) -> None:
        if client not in self._events and len(self._events) >= MAX_TRACKED:
            for known in list(self._events):
                self.wait(known)  # Drops clients with no recent events.
            if len(self._events) >= MAX_TRACKED:
                del self._events[next(iter(self._events))]
        self._events.setdefault(client, deque()).append(self._clock())


def _same(given: str, secret: str) -> bool:
    """Compare in constant time, so the time taken tells nothing."""
    return hmac.compare_digest(
        hashlib.sha256(given.encode("utf-8", "surrogatepass")).digest(),
        hashlib.sha256(secret.encode("utf-8", "surrogatepass")).digest(),
    )


class PublicAccess:
    def __init__(
        self, api_key: str, demo_code: str, cookie_secret: str, clock: Callable[[], float] = time.time
    ) -> None:
        self._api_key, self._demo_code, self._clock = api_key, demo_code, clock
        # The code is part of the signing key, so a new code also ends old cookies.
        self._sign_key = hmac.new(cookie_secret.encode(), demo_code.encode(), hashlib.sha256).digest()
        self._messages = Window(MESSAGES_PER_MINUTE, 60, clock)
        self._wrong = Window(WRONG_CODES_PER_ADDRESS, WRONG_CODE_SECONDS, clock)
        self._wrong_total = Window(WRONG_CODES_IN_TOTAL, WRONG_CODE_SECONDS, clock)
        self._ai_day, self._ai_used = -1, 0

    @classmethod
    def from_env(
        cls, env: Mapping[str, str], clock: Callable[[], float] = time.time
    ) -> "PublicAccess | None":
        """None means local mode. Any value except empty or 0 turns public mode on."""
        if env.get("PUBLIC_MODE", "").strip() in ("", "0"):
            return None
        values = {name: env.get(name, "").strip() for name in MIN_LENGTH}
        bad = [f"{n} (at least {MIN_LENGTH[n]} characters)" for n, v in values.items() if len(v) < MIN_LENGTH[n]]
        if bad:
            raise PublicModeError("Public mode cannot start. Missing or too short: " + ", ".join(bad))
        return cls(values["API_KEY"], values["DEMO_CODE"], values["COOKIE_SECRET"], clock)

    # ---------- Access ----------

    def _signature(self, payload: str) -> str:
        return hmac.new(self._sign_key, payload.encode("utf-8", "surrogatepass"), hashlib.sha256).hexdigest()

    def new_cookie(self) -> str:
        payload = f"{int(self._clock()) + COOKIE_SECONDS}.{secrets.token_urlsafe(16)}"
        return f"{payload}.{self._signature(payload)}"

    def visitor_from_cookie(self, cookie: str) -> str | None:
        """The random visitor id, or None if the cookie is changed or too old."""
        payload, _, signature = cookie.rpartition(".")
        if not payload or not _same(signature, self._signature(payload)):
            return None
        expires, _, visitor = payload.partition(".")
        return visitor if int(expires) > self._clock() else None

    def client(self, api_key: str | None, cookie: str | None) -> str | None:
        """Who is asking, or None if they may not chat."""
        if api_key and _same(api_key, self._api_key):
            return "api"
        visitor = self.visitor_from_cookie(cookie) if cookie else None
        return f"web:{visitor}" if visitor else None

    def code_is_right(self, code: str, address: str) -> bool:
        if _same(code.strip(), self._demo_code):
            return True
        self._wrong.add(address)
        self._wrong_total.add("all")
        return False

    # ---------- Limits ----------

    def code_wait(self, address: str) -> int:
        return max(self._wrong.wait(address), self._wrong_total.wait("all"))

    def message_wait(self, client: str) -> int:
        """Count one message. More than 0 means the client must wait."""
        wait = self._messages.wait(client)
        if not wait:
            self._messages.add(client)
        return wait

    def ai_used_today(self) -> int:
        today = int(self._clock() // 86400)  # UTC days
        if today != self._ai_day:
            self._ai_day, self._ai_used = today, 0
        return self._ai_used

    def use_ai(self) -> None:
        if self.ai_used_today() >= AI_ANSWERS_PER_DAY:
            raise DailyLimit
        self._ai_used += 1

    def limit_ai(self, ai: AI | None) -> AI | None:
        return DailyLimitedAI(ai, self) if ai else None


class DailyLimitedAI:
    """Stops AI use after the daily limit. The app then shows the fixed steps."""

    def __init__(self, ai: AI, access: PublicAccess) -> None:
        self._ai, self._access = ai, access

    async def understand(self, masked_message: str) -> Understanding:
        self._access.use_ai()  # Counted at the start, because a failed answer also uses Groq's limit.
        return await self._ai.understand(masked_message)

    async def write(self, approved: Reply, facts: Understanding, language: Language) -> Draft:
        return await self._ai.write(approved, facts, language)

    async def is_safe(
        self, approved: Reply, draft: Draft, facts: Understanding, language: Language
    ) -> bool:
        return await self._ai.is_safe(approved, draft, facts, language)
