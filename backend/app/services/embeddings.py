"""Embeddings using the user’s Gemini key and the configured index model."""
from __future__ import annotations

import hashlib
from collections import OrderedDict

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com"
_GEMINI_BATCH_SIZE = 32
_GEMINI_MAX_CHARS = 10000  # well under the ~2048-token input limit

_CACHE_MAX = 2048
_cache: OrderedDict[str, list[float]] = OrderedDict()


def _key(text: str, purpose: str) -> str:
    settings = get_settings()
    scope = "|".join((
        settings.embedding_provider,
        settings.embedding_model,
        str(settings.embedding_dim_for_model),
        purpose,
    ))
    return hashlib.sha256(f"{scope}|{text}".encode("utf-8")).hexdigest()


def _cache_get(key: str) -> list[float] | None:
    vec = _cache.get(key)
    if vec is not None:
        _cache.move_to_end(key)
    return vec


def _cache_put(key: str, vec: list[float]) -> None:
    _cache[key] = vec
    _cache.move_to_end(key)
    while len(_cache) > _CACHE_MAX:
        _cache.popitem(last=False)


def reset_cache_for_tests() -> None:
    _cache.clear()


async def _embed_batch(client: httpx.AsyncClient, texts: list[str]) -> list[list[float]]:
    """Embed a batch: try modern /api/embed, fall back to per-prompt /api/embeddings."""
    settings = get_settings()
    try:
        resp = await client.post(
            "/api/embed",
            json={"model": settings.embedding_model, "input": texts, "truncate": False},
        )
        if resp.status_code in (404, 405):
            raise httpx.HTTPStatusError("batch endpoint unavailable", request=resp.request, response=resp)
        if resp.status_code >= 400:
            body = resp.text[:300]
            if "context length" in body:
                # Oversized input: retry with truncation instead of failing
                # the whole ingestion pipeline.
                logger.warning("Ollama rejected oversized input; retrying with truncate=true")
                resp = await client.post(
                    "/api/embed",
                    json={"model": settings.embedding_model, "input": texts, "truncate": True},
                )
                if resp.status_code < 400:
                    return resp.json()["embeddings"]
                body = resp.text[:300]
            # Surface Ollama's actual reason (raise_for_status drops the body).
            raise RuntimeError(
                f"Ollama /api/embed returned {resp.status_code}: "
                f"{body} (input length={sum(len(t) for t in texts)} chars)"
            )
        return resp.json()["embeddings"]
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code not in (404, 405):
            raise
        logger.debug("Ollama /api/embed unavailable, using /api/embeddings per text")
        vectors: list[list[float]] = []
        for text in texts:
            r = await client.post(
                "/api/embeddings",
                json={"model": settings.embedding_model, "prompt": text},
            )
            r.raise_for_status()
            vectors.append(r.json()["embedding"])
        return vectors


async def _embed_gemini(texts: list[str], purpose: str, api_key: str) -> list[list[float]]:
    """Embed via the Gemini REST API — one vector per input text, always."""
    settings = get_settings()
    model = settings.embedding_model
    dim = settings.embedding_dim_for_model
    task_type = "RETRIEVAL_QUERY" if purpose == "query" else "RETRIEVAL_DOCUMENT"
    base = (settings.gemini_api_base or GEMINI_API_BASE).rstrip("/")
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
    vectors: list[list[float]] = []
    async with httpx.AsyncClient(base_url=base, timeout=120) as client:
        for start in range(0, len(texts), _GEMINI_BATCH_SIZE):
            batch = texts[start:start + _GEMINI_BATCH_SIZE]
            requests = [
                {
                    "model": f"models/{model}",
                    "content": {"parts": [{"text": t[:_GEMINI_MAX_CHARS]}]},
                    "taskType": task_type,
                    "outputDimensionality": dim,
                }
                for t in batch
            ]
            resp = await client.post(f"/v1beta/models/{model}:batchEmbedContents", json={"requests": requests}, headers=headers)
            if resp.status_code >= 400:
                raise RuntimeError(f"Gemini embedding request failed (HTTP {resp.status_code}). Check your provider key and quota.")
            payload = resp.json()
            items = payload.get("embeddings", [])
            if len(items) != len(batch):
                raise RuntimeError(
                    f"Gemini returned {len(items)} embeddings for {len(batch)} texts; refusing a partial batch"
                )
            for item in items:
                values = item.get("values", [])
                if len(values) != dim:
                    raise RuntimeError(
                        f"Gemini returned dim={len(values)}, expected {dim}; refusing to mix vector spaces"
                    )
                vectors.append(values)
    return vectors


async def embed_texts(texts: list[str], purpose: str = "document") -> list[list[float]]:
    """Return one embedding vector per input text (cached, batched).

    purpose is "document" for indexed chunks and "query" for search/ask
    inputs; providers that distinguish retrieval roles (Gemini taskType) and
    the cache key both honour it.
    """
    if not texts:
        return []

    from app.services.commerce import CommerceError, provider_route
    settings = get_settings()
    route = provider_route("embeddings")
    if (settings.embedding_provider != "gemini" or route["provider"] != "gemini"
            or route["model"] != settings.embedding_model):
        raise CommerceError("EMBEDDING_MIGRATION_REQUIRED", "Configure a compatible Gemini index before generating embeddings.", 409)
    # Do not share cached user content across accounts or bypass provider billing.
    return await _embed_gemini(texts, purpose, route["key"])


async def embed_text(text: str, purpose: str = "document") -> list[float]:
    """Convenience wrapper for embedding a single string."""
    result = await embed_texts([text], purpose=purpose)
    return result[0]
