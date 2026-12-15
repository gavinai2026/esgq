"""Small text cleanups used while reading files."""

import re

from esgq.errors import IngestError


def decode_bytes(data: bytes, *, source: str) -> str:
    """Decode UTF-8, including a leading BOM, and fall back to Windows-1252."""

    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return data.decode("cp1252")
        except UnicodeDecodeError as exc:
            raise IngestError(f"Could not decode {source} as text.") from exc


def clean_text(text: str) -> str:
    """Trim lines and collapse long runs of blank lines."""

    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    output: list[str] = []
    blank = 0
    for line in lines:
        if line == "":
            blank += 1
            if blank <= 1 and output:
                output.append("")
            continue
        blank = 0
        output.append(line)
    return "\n".join(output).strip()
