"""Provider-independent LLM adapter interface."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import AsyncIterator, Dict, List


@dataclass
class ProviderResult:
    text: str
    truncated: bool = False


class ProviderError(Exception):
    """Raised when an AI provider fails, times out, or hits rate limits."""

    def __init__(self, provider: str, message: str, retryable: bool = True) -> None:
        super().__init__(message)
        self.provider = provider
        self.retryable = retryable


class BaseAIProvider(ABC):
    """Abstract base class for cloud and local AI response providers."""

    name: str

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if credentials/configuration are present."""

    @abstractmethod
    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        history: List[Dict[str, str]],
        max_tokens: int = 1200,
    ) -> ProviderResult:
        """Generate a complete response with truncation metadata."""

    @abstractmethod
    async def stream(
        self,
        system_prompt: str,
        user_prompt: str,
        history: List[Dict[str, str]],
    ) -> AsyncIterator[str]:
        """Stream response text chunks."""
