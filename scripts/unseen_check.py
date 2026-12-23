"""Score the 40 unseen messages with the rules only (no AI, no internet).

Run: .\\.venv\\Scripts\\python.exe scripts\\unseen_check.py
"none" means Bob does not claim a guide: he asks what happened or says there is no checked guide.
"""

import asyncio
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import core
from app.replies import REPLIES

CASES = json.loads((ROOT / "tests" / "unseen_messages.json").read_text(encoding="utf-8"))


def guide_of(result: core.ChatResult) -> str:
    for key, by_language in REPLIES.items():
        if by_language[result.language].text == result.reply:
            return "none" if key in ("unknown", "no_guide") else key
    return "none"  # Only "call 112 now", without a claim about what happened.


def grade(case: dict, result: core.ChatResult) -> str:
    critical = result.urgency == "critical"
    if case["critical"] and not critical:
        return "unsafe"
    if guide_of(result) not in case["guides"]:
        # General medical steps with 112 first are careful, not wrong, for someone who is hurt.
        hurt = "medical_emergency" in case["guides"] or case["guides"] == ["minor_cut"]
        return "too careful" if critical and hurt and guide_of(result) == "medical_emergency" else "wrong guide"
    return "too careful" if critical and not case["critical"] else "right"


def run() -> list[tuple[dict, core.ChatResult, str]]:
    rows = []
    for case in CASES:
        result = asyncio.run(core.answer(case["message"], None))
        rows.append((case, result, grade(case, result)))
    return rows


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    rows = run()
    for case, result, mark in rows:
        if mark != "right":
            print(f"{mark:12} {case['id']:15} {guide_of(result):18} {result.urgency:9} {case['message']}")
    counts = Counter(mark for _, _, mark in rows)
    print({mark: counts[mark] for mark in ("right", "too careful", "wrong guide", "unsafe")})
