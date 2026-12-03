# file: app/uploads.py
from pathlib import PureWindowsPath

from fastapi import UploadFile
from pydantic import ValidationError

from app.errors import PayloadTooLarge, Unprocessable
from app.schemas import NoteCreate

ALLOWED_SUFFIXES = (".md", ".txt")


async def read_limited(upload: UploadFile, max_bytes: int) -> bytes:
    """Read the upload in 64 KB chunks and stop as soon as it's too big."""
    buf = bytearray()
    while chunk := await upload.read(64 * 1024):   # empty bytes = end of file -> loop ends
        buf += chunk
        if len(buf) > max_bytes:
            raise PayloadTooLarge(f"file is larger than {max_bytes // 1000} KB")
    return bytes(buf)


def safe_stem(filename: str | None) -> str:
    """'C:\\x\\..\\plan.md' or '../../plan.md' -> 'plan'. Never used as a path, only as a title."""
    name = PureWindowsPath(filename or "").name   # strips folders written with / or \
    return name.rsplit(".", 1)[0].strip() or "Untitled"


def check_suffix(filename: str | None) -> None:
    if not (filename or "").lower().endswith(ALLOWED_SUFFIXES):
        raise Unprocessable("only .md and .txt files are accepted")


def decode_text(raw: bytes) -> str:
    if b"\x00" in raw:
        raise Unprocessable("file looks binary, not text")
    try:
        return raw.decode("utf-8-sig")   # utf-8, and drops a Windows BOM if present
    except UnicodeDecodeError:
        raise Unprocessable("file must be UTF-8 text") from None


def note_from_text(text: str, filename: str | None, tags_csv: str) -> NoteCreate:
    """First '# heading' becomes the title; otherwise the file name. The rest is the body."""
    lines = text.splitlines()
    first = next((i for i, line in enumerate(lines) if line.strip()), None)   # first non-empty line
    if first is not None and lines[first].startswith("# "):
        title = lines[first][2:].strip()
        body = "\n".join(lines[first + 1 :]).strip()
    else:
        title = safe_stem(filename)
        body = text.strip()

    tags = [t for t in tags_csv.split(",")]
    try:
        # Reuse ALL the NoteCreate rules: max lengths, tag cleaning, extra fields...
        return NoteCreate(title=title[:200], body=body, tags=tags)
    except ValidationError as e:
        # our own validation failed: without this it would be a 500, not a 422
        errors = [{"loc": list(err["loc"]), "msg": err["msg"]} for err in e.errors()]
        raise Unprocessable("file content is not a valid note", errors=errors) from None
