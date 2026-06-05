from __future__ import annotations

import os

from semdiff.models import CodeUnit


class AnthropicSummaryClient:
    def __init__(self, model: str = "claude-haiku-4-5"):
        self.model = model
        self._client = None

    def available(self) -> bool:
        return bool(os.getenv("ANTHROPIC_API_KEY"))

    def _load_client(self):
        if self._client is None:
            try:
                from anthropic import Anthropic
            except ModuleNotFoundError as exc:
                raise RuntimeError("anthropic is not installed. Install project dependencies first.") from exc
            self._client = Anthropic()
        return self._client

    def summarize_delta(self, before: CodeUnit, after: CodeUnit) -> str | None:
        if not self.available():
            return None
        client = self._load_client()
        prompt = "\n".join(
            [
                "You are summarizing a semantic diff between two versions of the same code unit.",
                "Respond with exactly one sentence and focus only on behavioral change.",
                "",
                f"Before ({before.qualified_name} in {before.file_path}):",
                before.source,
                "",
                f"After ({after.qualified_name} in {after.file_path}):",
                after.source,
            ]
        )
        response = client.messages.create(
            model=self.model,
            max_tokens=120,
            temperature=0,
            messages=[{"role": "user", "content": prompt}],
        )
        if not response.content:
            return None
        block = response.content[0]
        return getattr(block, "text", None)
