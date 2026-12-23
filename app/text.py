"""Text matching for English, Hindi and Hinglish. Must never log message text."""

import re
import unicodedata


def normalise(text: str) -> str:
    """Make spelling variants equal: case, quotes, nukta, chandrabindu, joiners."""
    text = unicodedata.normalize("NFC", text).lower()
    text = re.sub("[\u200b-\u200d\u2060\ufeff\u093c]", "", text)
    text = text.replace("\u0901", "\u0902").replace("\u2019", "'").replace("\u2018", "'")
    return re.sub(r"\s+", " ", text)


def rule(*patterns: str) -> re.Pattern[str]:
    # \b does not work for Hindi because vowel signs are not word characters.
    # [ऀ-ॿ] would also contain the danda (।), so punctuation is left out.
    letter = "\\w\u0900-\u0963\u0966-\u097f"
    body = "|".join(patterns)
    body = unicodedata.normalize("NFC", body).replace("\u093c", "").replace("\u0901", "\u0902")
    return re.compile(f"(?<![{letter}])(?:{body})(?![{letter}])")


GAP = r"[^.!?।]{0,30}?"  # a few words inside the same sentence
