import pytest

from app.ingestion.text import MAX_BYTES
from app.ingestion.validation import validate_upload


def test_accepts_utf8_plain_text():
    assert validate_upload("notes.txt", "text/plain; charset=utf-8", "café".encode()) == "café"


@pytest.mark.parametrize(
    "filename,mime,data",
    [
        ("../notes.txt", "text/plain", b"hello"),
        ("notes.pdf", "text/plain", b"hello"),
        ("notes.txt", "application/pdf", b"hello"),
        ("notes.txt", "", b"hello"),
        ("notes.txt", "text/plain; charset=latin-1", b"hello"),
        ("notes.txt", "text/plain", b"\xff"),
        ("notes.txt", "text/plain", b"\x00"),
        ("notes.txt", "text/plain", b"x" * (MAX_BYTES + 1)),
    ],
)
def test_rejects_invalid_uploads(filename, mime, data):
    with pytest.raises(ValueError):
        validate_upload(filename, mime, data)
