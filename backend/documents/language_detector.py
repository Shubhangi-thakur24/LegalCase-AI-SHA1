"""Lightweight language detection for Hindi, English, and mixed text."""

import unicodedata


def detect_language(text: str) -> str | None:
    """Detect Devanagari, Latin, or mixed-script text.

    Returns:
        "hi" for predominantly Devanagari text,
        "en" for predominantly Latin text,
        "mixed" when both are substantially present,
        None when there is insufficient alphabetic text.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")

    devanagari = 0
    latin = 0

    for character in text:
        if not unicodedata.category(character).startswith("L"):
            continue

        name = unicodedata.name(character, "")

        if "DEVANAGARI" in name:
            devanagari += 1
        elif "LATIN" in name:
            latin += 1

    total = devanagari + latin

    if total < 5:
        return None

    if devanagari >= 5 and latin >= 5:
        if min(devanagari, latin) / total >= 0.15:
            return "mixed"

    return "hi" if devanagari > latin else "en"
