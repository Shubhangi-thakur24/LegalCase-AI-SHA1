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
        cp = ord(character)
        if 0x0900 <= cp <= 0x097F or "DEVANAGARI" in unicodedata.name(character, ""):
            devanagari += 1
            continue

        cat = unicodedata.category(character)
        if cat.startswith("L") and "LATIN" in unicodedata.name(character, ""):
            latin += 1

    total = devanagari + latin
    if total == 0:
        return None

    if devanagari > 0 and latin == 0:
        return "hi"

    if latin > 0 and devanagari == 0:
        return "en" if latin >= 2 else None

    # Both scripts are present
    ratio = min(devanagari, latin) / total
    if ratio >= 0.15:
        return "mixed"

    return "hi" if devanagari > latin else "en"
