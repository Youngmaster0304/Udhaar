"""Browser Web Speech adapter placeholder.

In this prototype the browser performs recognition and posts a transcript to
/parse. This adapter exists so the same interface can later accept audio.
"""
from .base import STTAdapter, STTError, STTResult


class BrowserSTT(STTAdapter):
    name = "browser"

    async def transcribe(
        self,
        audio: bytes,
        language: str = "auto",
        hint: str | None = None,
        keyterms: list[str] | None = None,
    ) -> STTResult:
        raise STTError(
            "Browser speech runs on the client and sends a transcript to /parse. "
            "Use /parse for browser mode, or configure a server STT provider."
        )
