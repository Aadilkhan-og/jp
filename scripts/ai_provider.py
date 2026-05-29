"""
AI Provider abstraction — supports Gemini (free) and OpenAI.
Reads GEMINI_API_KEY or OPENAI_API_KEY from environment / .env file.
"""

import os
import json
import logging
from pathlib import Path
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

ENV_PATH = Path(__file__).parent.parent / ".env"


def _load_env():
    """Load .env file into os.environ if it exists."""
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and value:
                os.environ.setdefault(key, value)


_load_env()


class AIProvider(ABC):
    """Base class for AI providers."""

    @abstractmethod
    async def generate(self, prompt: str, system: str = "", temperature: float = 0.7) -> str:
        ...

    @abstractmethod
    async def generate_json(self, prompt: str, system: str = "", temperature: float = 0.3) -> dict:
        ...


class GeminiProvider(AIProvider):
    """Google Gemini API provider (free tier: 15 RPM, 1M tokens/day)."""

    def __init__(self):
        self.api_key = os.environ.get("GEMINI_API_KEY", "")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY not set. Add it to .env or environment.")
        self.model = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"

    async def generate(self, prompt: str, system: str = "", temperature: float = 0.7) -> str:
        import aiohttp
        import asyncio

        # Rotate between keys if available
        keys = [self.api_key]
        key2 = os.environ.get("GEMINI_API_KEY_2", "")
        if key2 and key2 != self.api_key:
            keys.append(key2)

        parts = []
        if system:
            parts.append({"text": system})
        parts.append({"text": prompt})

        payload = {
            "contents": [{"parts": parts}],
            "generationConfig": {"temperature": temperature},
        }

        last_error = None
        for attempt in range(4):  # max 4 retries
            key = keys[attempt % len(keys)]
            url = f"{self.base_url}/models/{self.model}:generateContent?key={key}"

            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload) as resp:
                    if resp.status == 429:
                        body = await resp.text()
                        wait = min(30, 10 * (attempt + 1))
                        logger.warning(f"Rate limited (429), waiting {wait}s before retry {attempt + 1}...")
                        await asyncio.sleep(wait)
                        last_error = RuntimeError(f"Gemini API error {resp.status}: {body}")
                        continue
                    if resp.status != 200:
                        body = await resp.text()
                        raise RuntimeError(f"Gemini API error {resp.status}: {body}")
                    data = await resp.json()

            try:
                return data["candidates"][0]["content"]["parts"][0]["text"]
            except (KeyError, IndexError) as exc:
                raise RuntimeError(f"Unexpected Gemini response: {data}") from exc

        raise last_error or RuntimeError("Max retries exceeded for Gemini API")

    async def generate_json(self, prompt: str, system: str = "", temperature: float = 0.3) -> dict:
        system_with_json = (system + "\n" if system else "") + (
            "Respond ONLY with valid JSON. No markdown, no explanation, no code fences."
        )
        text = await self.generate(prompt, system=system_with_json, temperature=temperature)
        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
        return json.loads(text)


class OpenAIProvider(AIProvider):
    """OpenAI API provider."""

    def __init__(self):
        self.api_key = os.environ.get("OPENAI_API_KEY", "")
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY not set. Add it to .env or environment.")
        self.model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

    async def generate(self, prompt: str, system: str = "", temperature: float = 0.7) -> str:
        import aiohttp

        url = "https://api.openai.com/v1/chat/completions"
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload = {"model": self.model, "messages": messages, "temperature": temperature}
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload, headers=headers) as resp:
                if resp.status != 200:
                    body = await resp.text()
                    raise RuntimeError(f"OpenAI API error {resp.status}: {body}")
                data = await resp.json()

        return data["choices"][0]["message"]["content"]

    async def generate_json(self, prompt: str, system: str = "", temperature: float = 0.3) -> dict:
        system_with_json = (system + "\n" if system else "") + (
            "Respond ONLY with valid JSON. No markdown, no explanation, no code fences."
        )
        text = await self.generate(prompt, system=system_with_json, temperature=temperature)
        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
        return json.loads(text)


def get_provider() -> AIProvider:
    """Return the best available AI provider."""
    if os.environ.get("GEMINI_API_KEY"):
        logger.info("Using Gemini AI provider (free tier)")
        return GeminiProvider()
    if os.environ.get("OPENAI_API_KEY"):
        logger.info("Using OpenAI provider")
        return OpenAIProvider()
    raise ValueError(
        "No AI provider configured. Set GEMINI_API_KEY (recommended, free) "
        "or OPENAI_API_KEY in your .env file."
    )
