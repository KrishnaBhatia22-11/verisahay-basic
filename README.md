# VeriSahay

When something bad happens, people panic. They may not know what to do first or which number to call.
**VeriSahay** gives short first steps and the right Indian helplines in **English, Hindi and Hinglish**.
You tell **Bob**, a small round robot, what happened. Bob covers road accidents, medical emergencies, violence,
domestic violence and cyber fraud.

A general AI chatbot can invent a step or a phone number. Here the steps are written in advance, and AI only helps to
understand the message and reword a few simple steps. The most serious messages never go to the AI.

> **In a real emergency, call 112 first. Bob can't call for you.** No doctor, lawyer or language expert has reviewed
> the steps. See [Limits](#limits).

## Try it live

**<https://verisahay.onrender.com>**

- The free server sleeps when nobody uses it. The first visit can take **about a minute**.
- The chat asks for an access code. The access code and the API key are shared separately, not in this repository.
- Short on time? Follow the [3-minute demo](docs/DEMO_SCRIPT.md).

## Screenshots

![The web page: a comic street with Bob, and the first pictures to tap](docs/images/page.png)

| Normal answer | Critical answer | Bob on the laptop |
| --- | --- | --- |
| ![Cyber fraud steps in Hindi on a phone](docs/images/phone-chat.png) | ![A plain critical answer with 112 first](docs/images/phone-critical.png) | ![Bob's chat window on Windows](docs/images/desktop-chat.png) |

More pictures: [the calm reply for sadness](docs/images/phone-support.png), [the page with the chat open](docs/images/page-with-chat.png), [the opening](docs/images/opening.png)
and [the five scenes](docs/images/scenes.png).

## Features

**Safe answers**
- Danger signs are found by rules in code, for example not breathing, heavy bleeding, a weapon, fire, poisoning or
  self-harm. Bob then shows fixed steps at once, with 112 first and without AI.
- AI can raise the urgency of a message, but never lower it.
- Steps with a phone number or a safety condition are locked. AI never sees or changes them.
- If a check fails, the AI is slow or the internet is off, Bob shows the fixed steps.
- Bob refuses to help with hiding evidence or escaping the police.

**Answers that fit**
- Bob knows who needs help. For "mujhe saans nahi aa rahi" he speaks to you, for "papa ko saans nahi aa rahi" about
  someone else.
- A clearly small cut, or damage without injury, gets calmer steps. If a word is unknown, Bob stays careful.
- Sadness, stress or loneliness gets a kind, fixed reply with Tele-MANAS (14416) first. Signs of self-harm always come
  first and get their own reply.
- If no guide fits, Bob says so instead of forcing the wrong one.

**Private**
- Phone, Aadhaar, PAN, card, email and UPI details are hidden before any AI call.
- Messages are not logged or saved. **Hide** or Esc clears the chat.
- Bob never reads the screen, microphone or files.

**Three ways to use it**
- A comic-style web page, a floating Bob for Windows, and a connection for other apps by API or MCP.

## How it works

```mermaid
flowchart TD
    A[User message] --> B{Danger rules in code}
    B -->|Critical, self-harm, feelings, refusal, small cut or damage only| C[Fixed reply, no AI]
    B -->|Nothing found| D[Hide private details]
    D --> E{Layer 1: AI finds the incident, danger signs and facts}
    E -->|Danger sign| C
    E -->|Small talk or no guide fits| L[Honest fixed reply]
    E -->|A guide fits| K{Any step that may be reworded?}
    K -->|No| J[Fixed safe steps]
    K -->|Yes| F[AI rewords only those steps]
    F --> G{Layer 2a: code checks numbers, steps and language}
    G -->|Pass| H{Layer 2b: a second AI says safe?}
    H -->|Yes| I[Answer: Checked by two layers]
    G -->|Fail| J
    H -->|No| J
    D -.->|No key| J
    E -.->|Error or over 8 seconds| J
    F -.->|Error or over 8 seconds| J
    H -.->|Error or over 8 seconds| J
```

The main reply is always text written in advance. Layer 1 and the rewording use `gpt-oss-120b`. The second AI is a
different model, `qwen3.8-27b`. Both run on Groq.

| File | Work |
| --- | --- |
| `app/contacts.py`, `app/replies.py` | Helpline numbers with their sources, and the steps in three languages |
| `app/core.py` | Danger rules, hiding private details, checks and the whole flow |
| `app/who.py`, `app/feelings.py`, `app/calm.py`, `app/text.py` | Who needs help, feelings, calm words, and text matching |
| `app/ai.py` | Calls to the AI models |
| `app/main.py`, `app/public.py` | API and web page, and the key, access code and limits |
| `app/mcp_server.py` | MCP connector for AI agents |
| `app/web/` | The web page, drawings and fonts |
| `bob.py`, `run.py` | Bob for Windows, and the file that starts everything |
| `scripts/`, `tests/` | Drawing and checking scripts, and the tests |

Built with FastAPI, Groq, the MCP Python SDK and PySide6 (Qt). The fonts Bangers and Baloo 2 are stored in
`app/web/fonts` with their SIL Open Font Licences. All drawings are original.

## How to run it

You need Windows and Python 3.12. In PowerShell:

```powershell
git clone https://github.com/KrishnaBhatia22-11/verisahay-basic.git
cd verisahay-basic
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }   # then put your own Groq key in .env
.\.venv\Scripts\python.exe run.py
```

Bob appears at the bottom right. Click him to open or close the chat, and drag him to move him. Right-click him and
choose **Quit** to stop. Without a Groq key, Bob still works and shows only the fixed steps.

To see the web page on your own laptop, run this and open <http://127.0.0.1:8000>:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app
```

<details>
<summary>Settings for a public server</summary>

The live site runs on Render's free plan with [render.yaml](render.yaml). With `PUBLIC_MODE=1` the server refuses to
start if a secret is missing or short. The real values are typed into Render and are never in this repository.

| Setting | Rule |
| --- | --- |
| `API_KEY` | At least 24 characters, for the central project |
| `DEMO_CODE` | The access code for the web page, at least 8 characters |
| `COOKIE_SECRET` | At least 32 random characters |
| `GROQ_API_KEY` | Your Groq key. Without it, only fixed steps are shown |

- 10 messages a minute for each client, and 40 AI answers a day. After that, fixed steps.
- 5 wrong codes in 15 minutes from one address, and 50 from everyone together.
- The page saves nothing except one secure cookie that JavaScript cannot read.

</details>

## How the central project connects

Send the header `X-API-Key` with every request. Both ways give the same answers and share the same limits.

| Way | Address | Use it when |
| --- | --- | --- |
| API | `POST https://verisahay.onrender.com/v1/chat` | Your code decides when to ask Bob |
| MCP | `https://verisahay.onrender.com/mcp` | An AI agent decides |

Allow 90 seconds for the first call, because the free server may be asleep. Working Python examples, all fields and
all errors are in the [connection guide](docs/CONNECT.md).

## Test results

Measured on 23 December 2026 on Windows 11 with Python 3.12. Run the tests with `.\.venv\Scripts\python.exe -m pytest`.

| Test | Result |
| --- | --- |
| Automatic tests, with a fake AI and no internet | **1135 of 1135 passed** |
| 40 new everyday messages, rules only | First score: **32 right, 1 too careful, 7 unsafe** |
| 15 new breathing messages, rules only | First score: **7 of 15** treated as critical |
| 25 new messages about feelings, rules only | First score: **0 of 15** support, **1 of 10** self-harm |
| 10 more new self-harm messages, after the last big change | First score: **7 of 10** |
| First live check with the real AI | **3 of 8** cases passed. 4 of the others hit the free limit |
| Second live check, the 5 failed cases | **1 of 5** passed. The other 4 showed the correct fixed steps |
| Last 3 live messages | **3 of 3** passed both layers |
| Web page in Edge at 360, 768, 1366 and 1920 pixels | All checks passed |

The first scores are the honest ones. After the fixes, all of these messages pass, but the rules were changed using
those same messages. Details: [all results](docs/TEST_RESULTS.md) and [the 40 messages](docs/UNSEEN_TEST.md).

## Limits

- **It is not ready for use in real emergencies.** No doctor, lawyer or language expert has reviewed the steps, and
  nobody has test-called the helpline numbers.
- Bob cannot call anyone. The steps are general and are not medical or legal advice.
- The danger rules match words. They can miss unusual spellings, or treat a safe message as critical.
- **Signs of self-harm can be missed**, above all without AI. In the last fresh test the rules found 7 of 10.
- The AI makes mistakes. The checks block many of them, but not surely all.
- For problems such as a lost child, a stolen phone or stalking, Bob has no guide and says so.
- Names and addresses are not hidden before a message goes to Groq.
- Bob does not remember the message before.
- The free plans are small. After the daily limit, Bob shows only fixed steps.
- Not tested: real phones, a screen reader, other browsers than Edge, and a real AI agent using MCP.

## Future work

- Review by a doctor, a lawyer and language experts, and checking every helpline number.
- More Indian languages, and voice input with the user's permission.
- Follow-up questions that remember the current chat.
- A larger set of real-style test messages in all three languages.
