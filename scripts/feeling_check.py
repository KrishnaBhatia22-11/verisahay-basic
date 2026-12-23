"""Score the 25 new messages about feelings with the rules only.

Run: .\\.venv\\Scripts\\python.exe scripts\\feeling_check.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import core

CASES = json.loads((ROOT / "tests" / "feeling_messages.json").read_text(encoding="utf-8"))


def run() -> list[tuple[str, str, str]]:
    """Each message with the expected and the real guide. "none" means the rules did not decide."""
    found = ((case, core.rule_answer(case["message"])) for case in CASES)
    return [(case["message"], case["guide"], result.guide if result else "none") for case, result in found]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    rows = run()
    for message, expected, got in rows:
        if expected != got:
            print(f"missed: {message} | expected {expected}, got {got}")
    for guide in ("emotional_support", "emotional_support_other", "self_harm"):
        mine = [row for row in rows if row[1] == guide]
        print(guide, sum(row[1] == row[2] for row in mine), "of", len(mine))
