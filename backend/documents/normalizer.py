
"""
Bilingual legal text normalization for KanoonDrishti AI.

Supports Hindi (Devanagari), English, and mixed-language text.
Preserves legal content while applying conservative Unicode
and whitespace normalization.
"""

import re
import unicodedata


def normalize_text(text: str) -> str:
    """
    Normalize extracted legal text without translating or
    changing its substantive wording.

    Operations:
    - Validate the input type.
    - Normalize line endings.
    - Apply Unicode NFC normalization.
    - Remove unwanted control characters.
    - Normalize horizontal whitespace.
    - Preserve paragraph boundaries.
    - Remove leading and trailing whitespace.

    Args:
        text: Extracted Hindi, English, or mixed-language text.

    Returns:
        Normalized text.

    Raises:
        TypeError: If text is not a string.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")

    if not text:
        return ""

    # Standardize Windows, Unix, and old Mac line endings.
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # NFC composes equivalent Unicode sequences where possible.
    # It is more conservative than compatibility normalization.
    #
    # A letter whose composed form Unicode excludes is written in its
    # decomposed form. The letters are the same letters, and none of
    # them is dropped.
    text = unicodedata.normalize("NFC", text)

    # Remove control characters other than newline and tab.
    # Preserve Unicode letters, marks, punctuation, and symbols.
    text = "".join(
        character
        for character in text
        if character in "\n\t"
        or unicodedata.category(character) != "Cc"
    )

    normalized_lines = []

    for line in text.split("\n"):
        # Convert tabs and repeated horizontal whitespace to spaces.
        line = line.replace("\t", " ")
        line = re.sub(r" +", " ", line)
        normalized_lines.append(line.strip())

    text = "\n".join(normalized_lines)

    # Reduce excessive blank lines while retaining paragraph breaks.
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()
