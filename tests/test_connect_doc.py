"""docs/CONNECT.md must match the real API."""

import json
import re
from pathlib import Path
from typing import get_args

from app import core, public
from app.contacts import IncidentType, Language

DOC = (Path(__file__).parent.parent / "docs" / "CONNECT.md").read_text(encoding="utf-8")


def test_example_answer_has_the_real_shape():
    example = json.loads(re.search(r"```json\n(.*?)```", DOC, re.S)[1])
    assert set(example) == set(core.ChatResult.model_fields)
    core.ChatResult.model_validate(example)


def test_all_allowed_values_and_limits_are_listed():
    checked = get_args(core.ChatResult.model_fields["checked_by"].annotation)
    for value in (*get_args(IncidentType), *get_args(Language), *get_args(core.Urgency), *checked):
        assert f"`{value}`" in DOC
    assert f"{public.MESSAGES_PER_MINUTE} messages a minute" in DOC
    assert f"{public.AI_ANSWERS_PER_DAY} AI answers a day" in DOC
