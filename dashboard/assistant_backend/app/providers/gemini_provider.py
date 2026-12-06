"""Primary AI Provider: Google Gemini via the official google-genai SDK."""

import asyncio
from typing import AsyncIterator, Dict, List
from google import genai
from google.genai import types

from app.core.config import Settings
from app.providers.base import BaseAIProvider, ProviderError, ProviderResult


class GeminiProvider(BaseAIProvider):
    """Google Gemini adapter using current google-genai SDK and gemini-3.8-flash."""

    name = "gemini"

    def __init__(self, settings: Settings) -> None:
        self.api_key = settings.gemini_api_key.strip()
        self.model = settings.gemini_model
        self.timeout = settings.gemini_timeout_seconds

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def _build_contents(
        self, user_prompt: str, history: List[Dict[str, str]]
    ) -> List[types.Content]:
        contents: List[types.Content] = []
        for turn in history:
            role = "model" if turn.get("role") == "assistant" else "user"
            contents.append(
                types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=turn.get("content", ""))],
                )
            )
        contents.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=user_prompt)],
            )
        )
        return contents

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        history: List[Dict[str, str]],
        max_tokens: int = 2048,
    ) -> ProviderResult:
        if not self.is_configured():
            raise ProviderError(self.name, "Gemini API key is not configured.", retryable=False)

        client = genai.Client(api_key=self.api_key)
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.25,
            max_output_tokens=max_tokens,
        )
        contents = self._build_contents(user_prompt, history)
        try:
            response = await asyncio.wait_for(
                client.aio.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=config,
                ),
                timeout=self.timeout,
            )
            text = (response.text or "").strip()
            if not text:
                raise ProviderError(self.name, "Gemini returned an empty response.")
            finish_reason = ""
            if getattr(response, "candidates", None):
                finish_reason = str(getattr(response.candidates[0], "finish_reason", "") or "").upper()
            truncated = "MAX_TOKENS" in finish_reason or "LENGTH" in finish_reason
            return ProviderResult(text=text, truncated=truncated)
        except ProviderError:
            raise
        except Exception as exc:
            raise ProviderError(self.name, f"Gemini request failed: {type(exc).__name__}") from exc

    async def stream(
        self,
        system_prompt: str,
        user_prompt: str,
        history: List[Dict[str, str]],
    ) -> AsyncIterator[str]:
        if not self.is_configured():
            raise ProviderError(self.name, "Gemini API key is not configured.", retryable=False)

        client = genai.Client(api_key=self.api_key)
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.25,
            max_output_tokens=1024,
        )
        contents = self._build_contents(user_prompt, history)
        try:
            stream_resp = await asyncio.wait_for(
                client.aio.models.generate_content_stream(
                    model=self.model,
                    contents=contents,
                    config=config,
                ),
                timeout=self.timeout,
            )
            async for chunk in stream_resp:
                if chunk.text:
                    yield chunk.text
        except ProviderError:
            raise
        except Exception as exc:
            raise ProviderError(self.name, f"Gemini stream failed: {type(exc).__name__}") from exc
