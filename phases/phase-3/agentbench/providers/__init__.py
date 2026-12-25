from typing import Protocol

class Provider(Protocol):
    is_synthetic: bool
    async def complete(self, *, model: str, messages: list[dict],
                       max_tokens: int, params: dict) -> dict:
        """Return an OpenAI Chat Completions shaped dict."""
