"""Deterministic adapter for tests, demos and offline development."""
from .base import STTAdapter, STTResult


class MockSTT(STTAdapter):
    name = "mock"

    def __init__(self, default_text: str = "Sharma ji char so pachas udhar") -> None:
        self.default_text = default_text

    async def transcribe(
        self,
        audio: bytes,
        language: str = "auto",
        hint: str | None = None,
        keyterms: list[str] | None = None,
    ) -> STTResult:
        text = hint or self.default_text
        return STTResult(
            transcript=text,
            confidence=0.92,
            language="hi" if language == "auto" else language,
            alternatives=[
                {"transcript": text, "confidence": 0.92},
                {"transcript": text, "confidence": 0.88},
            ],
        )
