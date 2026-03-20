from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class LlmTarget:
    provider: str
    model: str


class LlmRegistry:
    def __init__(self, targets: list[LlmTarget]) -> None:
        self._targets = targets

    @classmethod
    def default(cls) -> "LlmRegistry":
        return cls(
            [
                LlmTarget(provider="openai", model="gpt-5.4"),
                LlmTarget(provider="ollama", model="qwen2.5-coder"),
            ]
        )

    def list_targets(self) -> list[LlmTarget]:
        return list(self._targets)

    def has_target(self, provider: str, model: str) -> bool:
        return any(
            target.provider == provider and target.model == model
            for target in self._targets
        )
