"""STT adapter interface. Swap providers without touching the routes."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class STTResult:
    transcript: str
    # None means the provider did not report transcript confidence. Callers
    # must then require an explicit tap instead of auto-saving.
    confidence: float | None = 1.0
    confidence_reported: bool = True
    language: str = "hi"
    alternatives: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "transcript": self.transcript,
            "confidence": self.confidence,
            "confidence_reported": self.confidence_reported,
            "language": self.language,
            "alternatives": self.alternatives,
        }


class STTError(RuntimeError):
    """Raised when a provider is unavailable or misconfigured."""


class STTAdapter(ABC):
    """Implement this to plug in browser speech, a cloud Indic STT, or a mock."""

    name: str = "base"

    @abstractmethod
    async def transcribe(
        self,
        audio: bytes,
        language: str = "auto",
        hint: str | None = None,
        keyterms: list[str] | None = None,
    ) -> STTResult:
        """Turn audio bytes into a transcript plus ranked alternatives."""
        raise NotImplementedError
