def chunk_text(
    text: str,
    chunk_size: int = 800,
    overlap: int = 120,
) -> tuple[str, ...]:
    """Split text into overlapping chunks, preferring whitespace boundaries."""

    if not isinstance(text, str):
        raise TypeError("text must be a string")

    if (
        isinstance(chunk_size, bool)
        or not isinstance(chunk_size, int)
        or chunk_size < 1
    ):
        raise ValueError("chunk_size must be a positive integer")

    if (
        isinstance(overlap, bool)
        or not isinstance(overlap, int)
        or overlap < 0
    ):
        raise ValueError("overlap must be a non-negative integer")

    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    text = text.strip()
    if not text:
        return ()

    chunks: list[str] = []
    start = 0
    text_length = len(text)

    while start < text_length:
        end = min(start + chunk_size, text_length)

        if end < text_length:
            # Prefer a whitespace boundary without making chunks too short.
            minimum_boundary = start + chunk_size // 2
            boundary = max(
                text.rfind("\n", minimum_boundary, end),
                text.rfind(" ", minimum_boundary, end),
                text.rfind("\t", minimum_boundary, end),
            )

            if boundary > start:
                end = boundary

        chunk = text[start:end].strip()
        if chunk:
            if not chunks or chunk != chunks[-1]:
                chunks.append(chunk)

        if end >= text_length:
            break

        # Guarantee forward progress while retaining the requested overlap.
        next_start = end - overlap
        start = max(start + 1, next_start)

    return tuple(chunks)
