"""Cloud Indic STT adapter stub.

Set STT_PROVIDER=cloud and implement transcribe() with your provider's SDK.
Credentials must come from environment variables, never from code.
"""
from .base import STTAdapter, STTError, STTResult


class CloudSTT(STTAdapter):
    name = "cloud"

    async def transcribe(
        self,
        audio: bytes,
        language: str = "auto",
        hint: str | None = None,
        keyterms: list[str] | None = None,
    ) -> STTResult:
        raise STTError(
            "Cloud STT is not configured. Add your provider SDK and API key in .env, "
            "then implement CloudSTT.transcribe()."
        )
