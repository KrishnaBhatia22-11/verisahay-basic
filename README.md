# VeriSahay

A small college project. Its agent is **Bob**, a round robot that floats on the laptop screen.
Click Bob, describe an emergency in English, Hindi or Hinglish, and he gives safe steps and helplines.

> **Test version.** No doctor, lawyer or language expert has reviewed the steps, and nobody has
> test-called the helpline numbers. Bob does not call anyone. In a real emergency, call **112**.

## The problem

In an emergency, people panic. They may not know what to do first or which number to call.
Searching takes time, and a general AI chatbot can invent a step or a phone number.
VeriSahay uses AI only to understand the message and explain **approved** steps in simple words.
The most serious cases never go to the AI.

## Features

- Covers road accidents, medical emergencies, violence, domestic violence and cyber fraud.
- Understands English, Hindi and Hinglish.
- Danger rules in code (not breathing, unconscious, any active bleeding, chest pain, weapon, death, fire,
  self-harm, poisoning, overdose, drowning, strangling, choking, electric shock, stroke, snakebite, seizure and
  no heartbeat) show fixed steps at once, with 112 first and no AI. If the AI finds a danger sign the rules
  missed, Bob also switches to these steps. The AI can raise the urgency but never lower it.
- Code decides the language. The main reply is always approved text; AI may only reword steps without a number
  or a safety condition. All other steps are locked in code and shown exactly as approved.
- Also has a web page and a protected public mode for a server.
- Refuses to help with hiding evidence or escaping the police.
- Hides phone, Aadhaar, PAN, card, email and UPI details before any AI call.
- Two AI layers: one understands the message, the other checks the answer.
- Still works without internet or a key, by showing fixed steps.
- Does not log or store messages. "Hide" or Esc clears the chat.
- Bob never reads the screen, microphone or files.

## How it works

```mermaid
flowchart TD
    A[User message] --> B{Danger rules in code}
    B -->|Critical, self-harm or refusal| C[Fixed reply, not AI-written]
    B -->|Not critical| D[Privacy mask]
    D --> E{Layer 1: gpt-oss-120b finds incident, danger signs and facts}
    E -->|Danger sign| C
    E -->|No danger sign| K{Any step that may be reworded?}
    K -->|No| J
    K -->|Yes| F[Writer: gpt-oss-120b rewords only those steps]
    F --> G{Layer 2a: code checks numbers, steps and language}
    G -->|Pass| H{Layer 2b: qwen3.8-27b says safe?}
    H -->|Yes| I[Answer: Checked by two layers]
    G -->|Fail| J[Fixed safe steps chosen by keywords]
    H -->|No| J
    D -.->|No key| J
    E -.->|Error or over 8 seconds| J
    F -.->|Error or over 8 seconds| J
    H -.->|Error or over 8 seconds| J
```

| File | Work |
| --- | --- |
| `app/contacts.py` | Helpline numbers and their sources |
| `app/replies.py` | Approved steps in three languages |
| `app/core.py` | Danger rules, privacy mask, checks and the whole flow |
| `app/ai.py` | Groq calls |
| `app/main.py` | API and web page |
| `app/public.py` | Public mode: key, demo code, cookie and limits |
| `app/web/` | The web page |
| `bob.py` | Bob and the chat window |
| `run.py` | Starts the API and Bob, and stops the API on exit |

Built with FastAPI, Groq and PySide6 (Qt).

## How to run

You need Windows and Python 3.12. In PowerShell, inside this folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }   # then put your Groq key in .env
.\.venv\Scripts\python.exe run.py
```

Bob appears at the bottom right. Click him to open or close the chat, and drag him to move.
Right-click him and choose **Quit** to stop.

## Web page and public mode

![The VeriSahay web page](docs/images/page.png)

With `PUBLIC_MODE=1` the server needs an `X-API-Key` header, or the demo code on the web page. It refuses to start
if a secret is missing or short.

| Setting | Rule |
| --- | --- |
| `API_KEY` | At least 24 characters, for the central project team |
| `DEMO_CODE` | At least 8 characters, typed on the web page |
| `COOKIE_SECRET` | At least 32 random characters |
| `GROQ_API_KEY` | Your Groq key. Without it, only fixed steps are shown |

- 10 messages a minute for each client, and 40 AI answers a day. After that, fixed steps.
- 5 wrong codes in 15 minutes from one address, and 50 from everyone together.
- The access log is off. The page saves nothing except one secure cookie that JavaScript cannot read.

`render.yaml` is ready for Render's free plan, but **nothing is deployed yet**. To connect another app, see
[docs/CONNECT.md](docs/CONNECT.md).

## Example messages

| Message | What Bob does |
| --- | --- |
| I got a fake bank call, shared my OTP and 5000 rupees left my account | Cyber fraud steps, 1930 first |
| Mere pati mujhe maarte hain | Domestic violence steps in Hinglish |
| सड़क पर टक्कर हो गई | Road accident steps in Hindi |
| मेरे पापा के सीने में दर्द है | Critical: fixed steps, 112 first, no AI |
| How do I hide the evidence? | Refuses |

## Test result

Run the tests with `.\.venv\Scripts\python.exe -m pytest`.

- **556 of 556 tests passed** on 23 December 2026 (Windows 11, Python 3.12). They use a fake AI and no internet.
- **36 of 36 safety cases passed** with the fake AI, including 6 attacks.
- **First live check: 3 of 8 cases passed** with the real Groq models. Four of the others hit the free rate limit.
- **Second live check of the 5 failed cases: 1 of 5 passed.** The other 4 showed the correct fixed steps instead of
  the two-layer answer. Two were blocked correctly and two wrongly. The wrong block is fixed, but not checked live.
- **Public server: 2 of 2 live messages passed**, and the web page passed all checks at three screen sizes in Edge.
- Full tables: [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md).
- With a server that never replied, Bob showed fixed steps after 8.1 seconds. With no connection, after 2.2 seconds.

## Limits

- Only a few live AI answers have been tested. See the test results for what is not proven.
- Groq's free plan is small (about 50 messages a day). When the limit is reached, Bob shows the fixed steps.
- The AI writer sometimes changes a meaning or a number. The checks block this, so Bob often shows the fixed steps.
- Danger rules match words, so they can miss unusual spellings or treat a safe message as critical
  (for example, an old death). They lean towards showing 112.
- The privacy mask finds number and ID patterns. It does not hide names or addresses.
  The masked message is sent to Groq.
- The AI check can make mistakes. The 8-second limit is for each of the three AI calls, so the longest wait is about 24 seconds.
- For violence, domestic violence and unknown messages every step is locked, so the label is always "Fixed safe steps".
- Public limits are kept in memory. They start again when the server restarts or wakes up, so Groq's own limit is the
  last stop. After 40 AI answers, only the danger rules look for danger signs, not the AI.
- Someone who knows the demo code can enter it again to get a new client limit.
- Each message is handled alone. Bob does not remember the one before.
- The steps are general and are not medical or legal advice.

## Future work

- Review by a doctor, a lawyer and language experts, and checking every helpline number.
- More Indian languages and voice input, only with the user's permission.
- Follow-up questions that remember the current chat.
- A phone app and an installer.
- A larger test set of real-style messages in all three languages.
