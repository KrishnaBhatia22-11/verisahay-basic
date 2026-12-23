"""The MCP connector for the central project: two tools at /mcp.

Built from the official Python SDK docs (mcp 2.4.1): https://py.sdk.modelcontextprotocol.io/
Never logs arguments. Errors never repeat them.
"""

import logging
from typing import Annotated, Any

from fastapi import FastAPI
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.shared.exceptions import MCPError
from pydantic import BaseModel, Field
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import Receive, Scope, Send

from app import core
from app.contacts import ALL_CONTACTS, BY_INCIDENT, Contact, IncidentType, Language

# The SDK can log tool names, arguments and errors.
logging.getLogger("mcp").setLevel(logging.CRITICAL)

CALL_112 = "In an emergency, call 112."
MAX_MESSAGE = 2000


class ContactList(BaseModel):
    contacts: list[Contact]


class SafeToolError(ToolError):
    """An error whose text we wrote ourselves, so it is safe to show."""


class PrivateMCPServer(MCPServer):
    """The SDK repeats rejected arguments in its errors. This server never does."""

    async def call_tool(self, name: str, arguments: dict[str, Any], context: Any = None) -> Any:
        try:
            return await super().call_tool(name, arguments, context)
        except MCPError:
            raise
        except Exception as error:
            cause = error.__cause__
            text = str(cause) if isinstance(cause, SafeToolError) else "Unknown tool or wrong arguments."
        raise ToolError(f"{text} {CALL_112}")


def build_mcp(app: FastAPI) -> MCPServer:
    server = PrivateMCPServer(
        "VeriSahay",
        instructions=(
            "Approved first steps and Indian helplines for incidents. A student demo, not for real "
            "emergencies. It has not called anyone. In an emergency, call 112."
        ),
        log_level=None,
    )

    def count_call() -> None:
        access = app.state.public
        if access and (wait := access.message_wait("api")):
            raise SafeToolError(f"Too many calls. Try again in {wait} seconds.")

    @server.tool()
    async def incident_get_guidance(
        message: Annotated[str, Field(description="What happened, in the user's own words. 1 to 2000 characters.")],
        language: Annotated[
            Language | None, Field(description="Answer language. Leave it out to use the language of the message.")
        ] = None,
    ) -> core.ChatResult:
        """Get approved, checked first steps and Indian helplines for something that happened.

        Use this when a user describes a road accident, a medical problem, violence, an unsafe home or
        cyber fraud in English, Hindi or Hinglish. Send the user's own words, with all the facts together,
        because each call is handled alone.

        Do not use it for general questions, diagnosis, legal advice or places outside India, and never
        make the user wait for it: if anyone is in danger, tell them to call 112 first.

        Bob has not called the police, an ambulance or anyone else. Show reply, every step, the contacts
        and the notice without changing them. If urgency is "critical", show 112 first.
        """
        count_call()
        if not message.strip() or len(message) > MAX_MESSAGE:
            raise SafeToolError(f"The message must have 1 to {MAX_MESSAGE} characters.")
        return await core.answer(message, app.state.ai, language=language)

    @server.tool()
    async def incident_find_contacts(
        incident_type: Annotated[
            IncidentType | None, Field(description="Leave it out to get all helplines.")
        ] = None,
    ) -> ContactList:
        """List official Indian helpline numbers, with what each is for and its source.

        Use this when the user only wants a number, such as the cyber fraud or women's helpline.

        Do not use it when the user describes something that happened: use incident_get_guidance, because
        it also gives safe steps. Do not use it for numbers outside India.

        Bob has not called any of these numbers, and nobody has test-called them. For any danger, call 112.
        """
        count_call()
        return ContactList(contacts=BY_INCIDENT[incident_type] if incident_type else ALL_CONTACTS)

    return server


def mcp_app(server: MCPServer, public: bool) -> Any:
    # Public: Render controls the Host header and every call needs the key. Browsers stay blocked,
    # because no Origin is allowed. Local: only localhost is accepted (the SDK's default).
    security = TransportSecuritySettings(validate_host=False, allowed_origins=[]) if public else None
    return server.streamable_http_app(
        stateless_http=True, json_response=True, transport_security=security, max_request_body_size=16_384
    )


class McpEndpoint:
    """Checks the API key, then hands the request to the MCP app. The web cookie is not accepted."""

    def __init__(self, app: FastAPI) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        access = self._app.state.public
        if access and access.client(Request(scope).headers.get("X-API-Key"), None) is None:
            response = JSONResponse({"error": f"Send a valid X-API-Key. {CALL_112}"}, 401)
            await response(scope, receive, send)
            return
        await self._app.state.mcp(scope, receive, send)
