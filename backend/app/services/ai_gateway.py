"""Per-user language-model adapters selected through explicit BYOK routing."""
from __future__ import annotations

import json
from typing import AsyncIterator
from urllib.parse import quote

import httpx

from app.core.config import get_settings
from app.services.commerce import CommerceError

OPENAI_COMPATIBLE = {
    "groq": "https://api.groq.com/openai/v1",
    "openai": "https://api.openai.com/v1",
    "mistral": "https://api.mistral.ai/v1",
}
ANTHROPIC_VERSION = "2023-06-01"


def _messages(prompt: str, system: str | None) -> list[dict[str, str]]:
    messages = [{"role": "system", "content": system}] if system else []
    messages.append({"role": "user", "content": prompt})
    return messages


def _text_content(value: object) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "".join(
            part.get("text", "") for part in value
            if isinstance(part, dict) and isinstance(part.get("text", ""), str)
        )
    return ""


async def generate(
    provider: str,
    key: str,
    prompt: str,
    system: str | None = None,
    model: str = "",
) -> str:
    """Generate with the selected user's provider key and selected model."""
    settings = get_settings()
    selected_model = model or (settings.gemini_llm_model if provider == "gemini" else settings.groq_model)
    try:
        if provider in OPENAI_COMPATIBLE:
            async with httpx.AsyncClient(base_url=OPENAI_COMPATIBLE[provider], timeout=180) as client:
                response = await client.post(
                    "/chat/completions",
                    headers={"Authorization": f"Bearer {key}"},
                    json={"model": selected_model, "messages": _messages(prompt, system), "stream": False},
                )
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
                text = _text_content(content)
        elif provider == "gemini":
            body: dict = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
            if system:
                body["systemInstruction"] = {"parts": [{"text": system}]}
            async with httpx.AsyncClient(timeout=180) as client:
                response = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{quote(selected_model, safe='')}:generateContent",
                    headers={"x-goog-api-key": key},
                    json=body,
                )
                response.raise_for_status()
                parts = response.json()["candidates"][0]["content"]["parts"]
                text = _text_content(parts)
        elif provider == "anthropic":
            body = {"model": selected_model, "max_tokens": 4096, "messages": [{"role": "user", "content": prompt}]}
            if system:
                body["system"] = system
            async with httpx.AsyncClient(base_url="https://api.anthropic.com", timeout=180) as client:
                response = await client.post(
                    "/v1/messages",
                    headers={"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION},
                    json=body,
                )
                response.raise_for_status()
                text = _text_content(response.json().get("content", []))
        else:
            raise CommerceError("UNSUPPORTED_CAPABILITY", "This provider is not enabled for language generation.")
        if not text.strip():
            raise ValueError("Empty provider response")
        return text.strip()
    except CommerceError:
        raise
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise CommerceError(
            "PROVIDER_REQUEST_FAILED",
            "Your selected AI provider could not complete this request. Check its status or key and retry.",
            502,
        ) from None


async def generate_stream(
    provider: str,
    key: str,
    prompt: str,
    system: str | None = None,
    model: str = "",
) -> AsyncIterator[str]:
    """Stream providers with compatible SSE; keep the selected provider fixed."""
    if provider not in OPENAI_COMPATIBLE:
        yield await generate(provider, key, prompt, system, model)
        return
    settings = get_settings()
    selected_model = model or settings.groq_model
    try:
        async with httpx.AsyncClient(base_url=OPENAI_COMPATIBLE[provider], timeout=180) as client:
            async with client.stream(
                "POST",
                "/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json={"model": selected_model, "messages": _messages(prompt, system), "stream": True},
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        return
                    try:
                        content = json.loads(data)["choices"][0]["delta"].get("content")
                    except (ValueError, KeyError, IndexError, TypeError):
                        continue
                    token = _text_content(content)
                    if token:
                        yield token
    except httpx.HTTPError as exc:
        raise CommerceError(
            "PROVIDER_REQUEST_FAILED",
            "Your selected AI provider could not complete this request. Check its status or key and retry.",
            502,
        ) from None
