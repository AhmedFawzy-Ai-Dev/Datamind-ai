"""Text chunking with configurable size and overlap (word-boundary aware)."""

from __future__ import annotations


def chunk_text(text: str, *, size: int = 800, overlap: int = 150) -> list[str]:
    text = (text or "").strip()
    if not text:
        return []
    if size <= 0:
        return [text]
    overlap = max(0, min(overlap, size - 1))
    words = text.split()
    chunks: list[str] = []
    current: list[str] = []
    length = 0
    for word in words:
        # +1 for the joining space
        if length + len(word) + 1 > size and current:
            chunks.append(" ".join(current))
            # start next chunk with a word-level overlap tail
            tail: list[str] = []
            tail_len = 0
            for w in reversed(current):
                if tail_len + len(w) + 1 > overlap:
                    break
                tail.insert(0, w)
                tail_len += len(w) + 1
            current = tail
            length = tail_len
        current.append(word)
        length += len(word) + 1
    if current:
        chunks.append(" ".join(current))
    return chunks
