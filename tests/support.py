"""Test helpers that are not part of the installed package."""

import json
from collections.abc import Callable

from esgq.llm.messages import ChatMessage

Messages = list[ChatMessage]
Responder = Callable[[Messages], str]


class ScriptedLLM:
    """A stand-in model that returns scripted JSON and records every call."""

    def __init__(self, content: str | Responder) -> None:
        self._content = content
        self.calls: list[Messages] = []
        self.model = "mock-model"

    def complete(
        self,
        messages: Messages,
        *,
        temperature: float = 0.0,
        json_mode: bool = False,
    ) -> str:
        self.calls.append(messages)
        if callable(self._content):
            return self._content(messages)
        return self._content

    def close(self) -> None:
        return None


def draft(
    *,
    status: str = "answered",
    answer: str | None = None,
    confidence: float = 0.8,
    citations: list[dict[str, str]] | None = None,
    notes: str | None = None,
) -> str:
    return json.dumps(
        {
            "status": status,
            "answer": answer,
            "confidence": confidence,
            "citations": citations or [],
            "notes": notes,
        }
    )


def build_plaintext_pdf(pages: list[list[str]]) -> bytes:
    """Build a small Helvetica PDF. Lines must be Latin-1."""

    def escape(text: str) -> str:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    def stream(lines: list[str]) -> bytes:
        commands = ["BT", "/F1 11 Tf", "72 740 Td", "14 TL"]
        if not lines:
            commands.append("( ) Tj")
        for index, line in enumerate(lines):
            shown = f"({escape(line)}) Tj" if index == 0 else f"T* ({escape(line)}) Tj"
            commands.append(shown)
        commands.append("ET")
        return ("\n".join(commands) + "\n").encode("latin-1")

    next_id = 4
    page_ids: list[int] = []
    content_ids: list[int] = []
    for _page in pages:
        page_ids.append(next_id)
        content_ids.append(next_id + 1)
        next_id += 2
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: f"<< /Type /Pages /Count {len(pages)} /Kids [{kids}] >>".encode("latin-1"),
        3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    }
    for lines, page_id, content_id in zip(pages, page_ids, content_ids, strict=True):
        body = stream(lines)
        objects[content_id] = b"<< /Length " + str(len(body)).encode("ascii") + b" >>\nstream\n" + body + b"endstream"
        objects[page_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Contents {content_id} 0 R /Resources << /Font << /F1 3 0 R >> >> >>"
        ).encode("latin-1")
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0] * next_id
    for object_id in range(1, next_id):
        offsets[object_id] = len(output)
        output.extend(f"{object_id} 0 obj\n".encode("ascii"))
        output.extend(objects[object_id])
        output.extend(b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {next_id}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for object_id in range(1, next_id):
        output.extend(f"{offsets[object_id]:010d} 00000 n \n".encode("ascii"))
    output.extend(f"trailer\n<< /Size {next_id} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    return bytes(output)
