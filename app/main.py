"""The API and the web page. Errors never repeat the user's message."""

import html
import os
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from starlette.exceptions import HTTPException
from starlette.routing import Route

from app import core
from app.contacts import CHILD, CYBER_FRAUD, EMERGENCY, WOMEN, IncidentType
from app.ai import create_ai
from app.mcp_server import McpEndpoint, build_mcp, mcp_app
from app.public import COOKIE_NAME, PublicAccess

WEB = Path(__file__).parent / "web"
MAX_BODY_BYTES = 16_384
CALL_112 = "In an emergency, call 112."
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; "
        "connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


def _inline_drawing(name: str) -> str:
    """Our own drawing as part of the page, so that style.css can move its pieces. Ids get the name in front."""
    drawing = (WEB / "art" / f"{name}.svg").read_text(encoding="utf-8").strip()
    drawing = re.sub(r'(\bid="|url\(#)', rf"\g<1>{name}-", drawing)
    return drawing.replace("<svg ", '<svg class="art" aria-hidden="true" focusable="false" ', 1)


def build_page() -> str:
    """The web page, with the footer helplines taken from contacts.py."""
    links = "".join(
        f'<li><a href="tel:{c.number}"><strong>{c.number}</strong> {html.escape(c.name)}</a></li>'
        for c in (EMERGENCY, CYBER_FRAUD, WOMEN, CHILD)
    )
    text = (WEB / "index.html").read_text(encoding="utf-8")
    for name, contact in (("emergency", EMERGENCY), ("cyber", CYBER_FRAUD), ("women", WOMEN), ("child", CHILD)):
        text = text.replace(f"{{{name}}}", contact.number)
    text = re.sub(r"<!-- art:([a-z-]+) -->", lambda found: _inline_drawing(found[1]), text)
    return text.replace("<!-- helplines -->", f"<ul>{links}</ul>")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    hint: IncidentType | None = None  # The topic tapped on the web page.

    @field_validator("message")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("blank")
        return value


class CodeRequest(BaseModel):
    code: str = Field(min_length=1, max_length=200)


class Refused(Exception):
    """A request that is not answered. The text always mentions 112."""

    def __init__(self, status: int, text: str, wait: int = 0) -> None:
        self.status, self.text, self.wait = status, f"{text} {CALL_112}", wait

    def response(self) -> JSONResponse:
        headers = {"Retry-After": str(self.wait)} if self.wait else None
        return JSONResponse({"error": self.text}, self.status, headers)


def _access(request: Request) -> PublicAccess | None:
    return request.app.state.public


def _client(request: Request) -> str | None:
    access = _access(request)
    if access is None:
        return "local"
    return access.client(request.headers.get("X-API-Key"), request.cookies.get(COOKIE_NAME))


async def allow_chat(request: Request) -> None:
    client = _client(request)
    if client is None:
        raise Refused(401, "Enter your access code or send a valid X-API-Key.")
    access = _access(request)
    if access and (wait := access.message_wait(client)):
        raise Refused(429, f"Too many messages. Try again in {wait} seconds.", wait)


def create_app(public: PublicAccess | None) -> FastAPI:
    """public=None is local mode: no keys and no limits."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        ai = create_ai()
        app.state.ai = public.limit_ai(ai) if public else ai
        server = build_mcp(app)
        app.state.mcp = mcp_app(server, public is not None)
        async with server.session_manager.run():
            yield

    # The API docs pages are off because they load outside scripts.
    app = FastAPI(title="VeriSahay", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.ai = None
    app.state.public = public

    @app.middleware("http")
    async def protect(request: Request, call_next) -> Response:
        if request.method == "POST":
            length = request.headers.get("content-length", "")
            if not length.isdecimal() or int(length) > MAX_BODY_BYTES:
                return Refused(413, "The message is too long.").response()
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        response.headers["Cache-Control"] = (
            "no-store" if request.url.path.startswith(("/v1/", "/mcp")) else "no-cache"
        )
        return response

    @app.exception_handler(Refused)
    async def refused(request: Request, error: Refused) -> JSONResponse:
        return error.response()

    @app.exception_handler(RequestValidationError)
    async def bad_request(request: Request, error: RequestValidationError) -> JSONResponse:
        return Refused(422, "Send a message of 1 to 2000 characters.").response()

    @app.exception_handler(HTTPException)
    async def other_error(request: Request, error: HTTPException) -> JSONResponse:
        return Refused(error.status_code, "This request is not possible.").response()

    @app.exception_handler(Exception)
    async def unexpected(request: Request, error: Exception) -> JSONResponse:
        return Refused(500, "Something went wrong.").response()

    @app.get("/v1/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/v1/chat", dependencies=[Depends(allow_chat)])
    async def chat(request: ChatRequest) -> core.ChatResult:
        return await core.answer(request.message, app.state.ai, hint=request.hint)

    @app.get("/v1/session")
    async def session(request: Request) -> dict[str, bool]:
        return {"unlocked": _client(request) is not None}

    @app.post("/v1/session")
    async def enter_code(body: CodeRequest, request: Request, response: Response) -> dict[str, bool]:
        if public:
            peer = request.client.host if request.client else "unknown"
            address = request.headers.get("CF-Connecting-IP", peer)[:64]
            if wait := public.code_wait(address):
                raise Refused(429, f"Too many wrong codes. Try again in {wait} seconds.", wait)
            if not public.code_is_right(body.code, address):
                raise Refused(401, "That code is not right.")
            response.set_cookie(
                COOKIE_NAME, public.new_cookie(), httponly=True, secure=True, samesite="strict", path="/"
            )
        return {"unlocked": True}

    page_html = build_page()

    @app.get("/", include_in_schema=False)
    async def page() -> HTMLResponse:
        return HTMLResponse(page_html)

    app.router.routes.append(Route("/mcp", endpoint=McpEndpoint(app)))
    app.mount("/static", StaticFiles(directory=WEB), name="static")
    return app


app = create_app(PublicAccess.from_env(os.environ))
