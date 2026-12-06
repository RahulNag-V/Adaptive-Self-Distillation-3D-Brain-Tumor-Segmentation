"""Secondary Fallback Provider: Groq API via official async Groq SDK."""

import asyncio
from typing import AsyncIterator, Dict, List
from groq import AsyncGroq

from app.core.config import Settings
from app.providers.base import BaseAIProvider, ProviderError, ProviderResult


class GroqProvider(BaseAIProvider):
    """Groq adapter activated automatically when Gemini fails or hits rate limits."""

    name = "groq"

    def __init__(self, settings: Settings) -> None:
        self.api_key = settings.groq_api_key.strip()
        self.model = settings.groq_model
        self.timeout = settings.groq_timeout_seconds

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def _build_messages(
        self, system_prompt: str, user_prompt: str, history: List[Dict[str, str]]
    ) -> List[Dict[str, str]]:
        messages = [{"role": "system", "content": system_prompt}]
        for turn in history:
            role = "assistant" if turn.get("role") == "assistant" else "user"
            messages.append({"role": role, "content": turn.get("content", "")})
        messages.append({"role": "user", "content": user_prompt})
        return messages

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        history: List[Dict[str, str]],
        max_tokens: int = 1024,
    ) -> ProviderResult:
        if not self.is_configured():
            raise ProviderError(self.name, "Groq API key is not configured.", retryable=False)

        client = AsyncGroq(api_key=self.api_key, max_retries=0)
        messages = self._build_messages(system_prompt, user_prompt, history)
        try:
            completion = await asyncio.wait_for(
                client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=0.25,
                    max_tokens=max_tokens,
                ),
                timeout=self.timeout,
            )
            choice = completion.choices[0]
            text = (choice.message.content or "").strip()
            if not text:
                raise ProviderError(self.name, "Groq returned an empty response.")
            truncated = getattr(choice, "finish_reason", None) == "length"
            return ProviderResult(text=text, truncated=truncated)
        except ProviderError:
            raise
        except Exception as exc:
            raise ProviderError(self.name, f"Groq request failed: {type(exc).__name__}") from exc

    async def stream(
        self,
        system_prompt: str,
        user_prompt: str,
        history: List[Dict[str, str]],
    ) -> AsyncIterator[str]:
        if not self.is_configured():
            raise ProviderError(self.name, "Groq API key is not configured.", retryable=False)

        client = AsyncGroq(api_key=self.api_key, max_retries=0)
        messages = self._build_messages(system_prompt, user_prompt, history)
        try:
            stream_resp = await asyncio.wait_for(
                client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=0.25,
                    max_tokens=512,
                    stream=True,
                ),
                timeout=self.timeout,
            )
            async for chunk in stream_resp:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    yield delta
        except ProviderError:
            raise
        except Exception as exc:
            raise ProviderError(self.name, f"Groq stream failed: {type(exc).__name__}") from exc
