"""The small interface every language model client implements."""

from typing import Protocol

from esgq.llm.messages import ChatMessage


class LLMClient(Protocol):
    """A chat completion client. Implementations must not be tied to one vendor."""

    @property
    def model(self) -> str:
        """Model name as the server expects it."""

    def complete(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.0,
        json_mode: bool = False,
    ) -> str:
        """Return the assistant message text."""
