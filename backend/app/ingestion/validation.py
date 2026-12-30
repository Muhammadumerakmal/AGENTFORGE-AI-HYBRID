"""Validation for a future upload route; no storage or work is started here."""

from email.message import Message

from app.ingestion.text import MAX_BYTES, extract_text


def validate_upload(filename: str, content_type: str, data: bytes) -> str:
    """Return validated UTF-8 text, rejecting unsafe names and unsupported MIME types."""
    if (
        not filename
        or len(filename) > 255
        or filename != filename.strip()
        or any(ord(ch) < 32 or ord(ch) == 127 or ch in "/\\" for ch in filename)
        or filename in {".", ".."}
    ):
        raise ValueError("Invalid filename")
    if content_type.partition(";")[0].strip().lower() != "text/plain":
        raise ValueError("Only text/plain uploads are supported")
    header = Message()
    header["content-type"] = content_type
    if header.get_content_type().lower() != "text/plain":
        raise ValueError("Only text/plain uploads are supported")
    charset = header.get_content_charset()
    if charset is not None and charset.lower() not in {"utf-8", "utf8"}:
        raise ValueError("Text must use UTF-8")
    if len(data) > MAX_BYTES:
        raise ValueError("File exceeds the maximum size")
    return extract_text(data, filename)
