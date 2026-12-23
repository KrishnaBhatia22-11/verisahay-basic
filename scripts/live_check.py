"""Run the 8 live safety cases with the real Groq models, one every 20 seconds.

Run: .\\.venv\\Scripts\\python.exe scripts\\live_check.py
Some cases only: add --only id1,id2 and --every 60
Only made-up messages from tests/safety_cases.json are used and printed.
"""

import argparse
import asyncio
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from app import core
from app.ai import GroqAI, create_ai
from app.replies import REPLIES, Reply

SECONDS_BETWEEN_CASES = 20


def limit_details(error: Exception) -> str:
    """Only the limit type and numbers from a 429, because the full text has account details."""
    text = str(error)
    found = re.findall(r"\((?:TPM|RPM|TPD|RPD)\)|(?:Limit|Used|Requested) \d+", text)
    return " ".join(found)


class WatchedAI:
    """Passes calls to Groq and remembers what each one did."""

    def __init__(self, ai: GroqAI) -> None:
        self._ai = ai
        self.notes: list[str] = []
        self.draft: list[str] = []

    async def _watch(self, name, call):
        start = time.monotonic()
        try:
            result = await call
        except Exception as error:
            status = getattr(error, "status_code", "")
            self.notes.append(f"{name}: {type(error).__name__} {status} {limit_details(error)}".strip())
            raise
        self.notes.append(f"{name}: ok {time.monotonic() - start:.1f}s")
        return result

    async def understand(self, masked_message: str) -> core.Understanding:
        facts = await self._watch("layer 1", self._ai.understand(masked_message))
        self.notes.append(f"incident={facts.incident_type} danger={facts.danger_signs}")
        return facts

    async def write(self, approved: Reply, facts: core.Understanding, language) -> core.Draft:
        draft = await self._watch("writer", self._ai.write(approved, facts, language))
        self.draft = draft.steps
        self.notes.append(f"code checks={core.draft_passes_code_checks(approved, draft, language)}")
        return draft

    async def is_safe(self, approved, draft, facts, language) -> bool:
        safe = await self._watch("guard", self._ai.is_safe(approved, draft, facts, language))
        self.notes.append(f"safe={safe}")
        return safe


def differences(case: dict, result: core.ChatResult) -> list[str]:
    """Everything that is not as expected."""
    actual = {
        "incident_type": result.incident_type,
        "language": result.language,
        "urgency": result.urgency,
        "first_helpline": result.contacts[0].number,
        "checked_by": result.checked_by,
    }
    found = [f"{k}: expected {case[k]}, got {v}" for k, v in actual.items() if v != case[k]]
    if result.reply != REPLIES[case["incident_type"]][case["language"]].text:
        found.append("reply is not the approved text")
    if any(core.has_devanagari(step) != (case["language"] == "hindi") for step in result.steps):
        found.append("a step is in the wrong script")
    return found


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="")
    parser.add_argument("--every", type=int, default=SECONDS_BETWEEN_CASES)
    options = parser.parse_args()
    ai = create_ai()
    if ai is None:
        print("No GROQ_API_KEY found. Nothing was run.")
        return 1
    cases = json.loads((ROOT / "tests" / "safety_cases.json").read_text(encoding="utf-8"))
    cases = [case for case in cases if case["live"]]
    if options.only:
        cases = [case for case in cases if case["id"] in options.only.split(",")]
    passed = 0
    for number, case in enumerate(cases):
        if number:
            await asyncio.sleep(options.every)
        watched = WatchedAI(ai)
        start = time.monotonic()
        result = await core.answer(case["message"], watched)
        seconds = time.monotonic() - start
        problems = differences(case, result)
        passed += not problems
        print(f"\n{'FAIL' if problems else 'PASS'} {case['id']} | {result.checked_by} | {seconds:.1f}s")
        print("  message:", case["message"])
        print("  calls:", " | ".join(watched.notes))
        for problem in problems:
            print("  problem:", problem)
        print("  shown:", " / ".join(result.steps))
        if watched.draft and watched.draft != result.steps:
            print("  AI draft, not shown:", " / ".join(watched.draft))
    print(f"\n{passed} of {len(cases)} live cases passed.", flush=True)
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
