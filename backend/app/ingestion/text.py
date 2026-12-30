"""Bounded UTF-8 extraction and deterministic character-offset chunking."""

from dataclasses import dataclass

MAX_BYTES = 1_000_000


@dataclass(frozen=True)
class Chunk:
    text: str
    start: int
    end: int


def extract_text(data: bytes, filename: str) -> str:
    if not filename.lower().endswith(".txt"):
        raise ValueError("Only .txt files are supported")
    if len(data) > MAX_BYTES:
        raise ValueError("File exceeds the maximum size")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("File must be UTF-8") from exc
    if not text.strip() or "\x00" in text:
        raise ValueError("File must contain non-empty text without NUL characters")
    return text


def chunk_text(text: str, size: int = 1200, overlap: int = 200) -> list[Chunk]:
    if size < 1 or overlap < 0 or overlap >= size:
        raise ValueError("Invalid chunk size or overlap")
    chunks: list[Chunk] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        chunks.append(Chunk(text[start:end], start, end))
        if end == len(text):
            break
        start = end - overlap
    return chunks
