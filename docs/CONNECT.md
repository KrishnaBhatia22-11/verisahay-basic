# Connect to VeriSahay

For the central project team. **Student demo, not for real emergencies.** Always show your users 112.

| | |
| --- | --- |
| Base URL | `https://YOUR-SERVICE.onrender.com` (placeholder, not deployed yet) |
| By API | `POST /v1/chat` |
| By MCP | `/mcp` (streamable HTTP), for AI agents |
| Health | `GET /v1/health` returns `{"status": "ok"}`, no key needed |
| Key | Header `X-API-Key`. Ask the VeriSahay team for it. Keep it on your server, never in a web page or in Git |

**The first call may take about a minute if the free server was asleep.** Use a timeout of 90 seconds.
Call from your server, not from a browser: CORS is closed.

Use the **API** if your code decides when to ask VeriSahay. Use **MCP** if an AI agent decides. Both give the same answer.

## Connect by API

`message` is the only field you need: text of 1 to 2000 characters in English, Hindi or Hinglish.
You may add `hint` with an `incident_type` value, if the user already picked a topic. The danger rules and the words always win over it.
Each message is handled alone, so send all the facts together.

```http
POST /v1/chat
Content-Type: application/json
X-API-Key: <your key>

{"message": "My scooter hit a wall and the mirror is broken"}
```

A real answer from a local test on 23 December 2026:

```json
{
  "incident_type": "road_accident",
  "language": "english",
  "urgency": "high",
  "reply": "Call 112 first. Then stop any heavy bleeding with firm pressure.",
  "steps": [
    "Call 112 and tell them your location.",
    "Stay safe from traffic.",
    "Press hard on heavy bleeding with a clean cloth and keep pressing.",
    "Do not move the injured person unless there is danger, such as fire or traffic."
  ],
  "contacts": [
    {
      "name": "Emergency",
      "number": "112",
      "use_for": "Police, fire, medical",
      "source": "https://india.gov.in/directory/helpline",
      "last_checked": "2026-12-23"
    },
    {
      "name": "National Ambulance Service",
      "number": "102",
      "use_for": "Ambulance",
      "source": "https://india.gov.in/directory/helpline",
      "last_checked": "2026-12-23"
    },
    {
      "name": "National highway helpline",
      "number": "1033",
      "use_for": "National highway emergencies",
      "source": "https://pib.gov.in/PressReleasePage.aspx?PRID=2310140",
      "last_checked": "2026-12-23"
    }
  ],
  "next_question": "Is the person awake and breathing?",
  "checked_by": "two_layers",
  "notice": "This app has not called the police or an ambulance. Test version: steps are not medically reviewed.",
  "guide": "road_accident",
  "source": null
}
```

## Allowed values

| Field | Values |
| --- | --- |
| `incident_type` | `road_accident`, `medical_emergency`, `violence`, `domestic_violence`, `cyber_fraud`, `unknown` |
| `language` | `english`, `hindi`, `hinglish` |
| `urgency` | `critical`, `high`, `medium` |
| `checked_by` | `two_layers` (AI reworded some steps and both checks passed), `fixed_steps` (approved text only) |
| `guide` | An `incident_type`, or `self_harm`, `refusal`, `minor_cut`, `no_guide`, `not_incident` |
| `source` | A web address or `null` |
| `next_question` | Text or `null` |
| `steps`, `contacts` | Lists in the order to show. At least one item each |

Show `reply`, all `steps`, `contacts` and `notice` without changing them. Self-harm messages and refused requests
have `incident_type` = `unknown` and their own reply.

## Errors

Every error is `{"error": "..."}` and says to call 112 in an emergency. It never repeats the message.

| Status | Meaning | What to do |
| --- | --- | --- |
| 401 | Key missing or wrong | Check `X-API-Key` |
| 413 | Request over 16 KB | Send a shorter message |
| 422 | Message missing, empty or over 2000 characters | Fix the message |
| 429 | Too many messages | Wait for the seconds in `Retry-After` |
| 500 | Something went wrong | Show 112 to the user and try once more later |

## Limits

- 10 messages a minute for the API key, API and MCP together. All your users share this.
- 40 AI answers a day for the whole server (UTC day). After that you still get the fixed steps with status 200.

## Python example for the API

```python
import os

import requests

BASE_URL = "https://YOUR-SERVICE.onrender.com"

try:
    response = requests.post(
        f"{BASE_URL}/v1/chat",
        headers={"X-API-Key": os.environ["VERISAHAY_API_KEY"]},
        json={"message": "Mere account se paise kat gaye"},
        timeout=90,
    )
    response.raise_for_status()
except requests.RequestException:
    print("VeriSahay could not answer. In an emergency, call 112.")
else:
    answer = response.json()
    print(answer["reply"])
    for number, step in enumerate(answer["steps"], 1):
        print(number, step)
    for contact in answer["contacts"]:
        print(contact["number"], contact["name"])
```

## Connect by MCP

| Tool | Arguments | Use it when |
| --- | --- | --- |
| `incident_get_guidance` | `message` (needed), `language` (optional: `english`, `hindi`, `hinglish`) | The user describes something that happened |
| `incident_find_contacts` | `incident_type` (optional, values above) | The user only wants a helpline number |

- Send the header `X-API-Key` with every request. A missing or wrong key gets status 401.
- Only tool calls count for the 10 a minute, not listing the tools.
- A tool error has `is_error` = true. It never repeats the message and says to call 112 in an emergency.
- Without `language`, the answer has the language and script of the message.
- Bob has not called anyone. Your agent must show `reply`, all `steps`, `contacts` and `notice` unchanged.

Any MCP client that supports streamable HTTP and your own headers can connect. With the official Python SDK
(`pip install mcp==2.4.1`):

```python
import asyncio
import os

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

MCP_URL = "https://YOUR-SERVICE.onrender.com/mcp"


async def main():
    headers = {"X-API-Key": os.environ["VERISAHAY_API_KEY"]}
    async with httpx2.AsyncClient(headers=headers, timeout=90) as http:
        async with Client(streamable_http_client(MCP_URL, http_client=http)) as client:
            tools = (await client.list_tools()).tools
            print([tool.name for tool in tools])

            answer = await client.call_tool(
                "incident_get_guidance", {"message": "Mere account se paise kat gaye"}
            )
            if answer.is_error:
                print(answer.content[0].text)
            else:
                print(answer.structured_content["reply"])
                print(answer.structured_content["steps"])

            numbers = await client.call_tool(
                "incident_find_contacts", {"incident_type": "cyber_fraud"}
            )
            print(numbers.structured_content["contacts"][0]["number"])


asyncio.run(main())
```

Built with the official docs for the MCP Python SDK 2.4.1:
[tools](https://py.sdk.modelcontextprotocol.io/servers/tools/),
[errors](https://py.sdk.modelcontextprotocol.io/servers/handling-errors/),
[adding MCP to an existing app](https://py.sdk.modelcontextprotocol.io/run/asgi/),
[deploying](https://py.sdk.modelcontextprotocol.io/run/deploy/) and
[client transports](https://py.sdk.modelcontextprotocol.io/client/transports/).
