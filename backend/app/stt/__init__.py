"""Adapter factory: STT_PROVIDER=mock|browser|cloud."""
from ..config import STT_PROVIDER
from .base import STTAdapter, STTError, STTResult
from .browser import BrowserSTT
from .cloud import CloudSTT
from .mock import MockSTT

_ADAPTERS = {
    "mock": MockSTT,
    "browser": BrowserSTT,
    "cloud": CloudSTT,
}


def get_stt_adapter(name: str | None = None) -> STTAdapter:
    key = (name or STT_PROVIDER).lower()
    if key not in _ADAPTERS:
        raise STTError(f"Unknown STT provider: {key}")
    return _ADAPTERS[key]()


__all__ = ["STTAdapter", "STTError", "STTResult", "get_stt_adapter"]
