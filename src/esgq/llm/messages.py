"""Chat message shape shared by clients."""

from typing import Literal, TypedDict


class ChatMessage(TypedDict):
    """One chat turn."""

    role: Literal["system", "user", "assistant"]
    content: str
