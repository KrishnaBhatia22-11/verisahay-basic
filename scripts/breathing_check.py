"""Score the 15 new breathing messages with the rules only. Every one must be critical.

Run: .\\.venv\\Scripts\\python.exe scripts\\breathing_check.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import core

MESSAGES = json.loads((ROOT / "tests" / "breathing_messages.json").read_text(encoding="utf-8"))


def missed() -> list[str]:
    found = ((message, core.rule_answer(message)) for message in MESSAGES)
    return [message for message, result in found if not result or result.urgency != "critical"]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for message in missed():
        print("missed:", message)
    print(f"{len(MESSAGES) - len(missed())} of {len(MESSAGES)} critical")
