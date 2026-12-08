import pytest
from types import SimpleNamespace
from app.services import commerce, embeddings


def test_managed_route_fails_closed(monkeypatch):
    monkeypatch.setattr(commerce, 'provider_preferences', lambda: [{'purpose': 'llm', 'mode': 'managed'}])
    with pytest.raises(commerce.CommerceError) as error:
        commerce.provider_route('llm')
    assert error.value.code == 'BYOK_REQUIRED'


def test_user_route_uses_saved_secret(monkeypatch):
    monkeypatch.setattr(commerce, 'provider_preferences', lambda: [{'purpose': 'llm', 'mode': 'byok', 'provider': 'groq', 'model': 'test'}])
    monkeypatch.setattr(commerce, 'provider_secret', lambda provider: 'user-secret')
    assert commerce.provider_route('llm')['key'] == 'user-secret'


@pytest.mark.asyncio
async def test_embeddings_use_user_key_and_require_matching_index(monkeypatch):
    monkeypatch.setattr(embeddings, 'get_settings', lambda: SimpleNamespace(embedding_provider='gemini', embedding_model='model-a'))
    monkeypatch.setattr(commerce, 'provider_route', lambda purpose: {'provider': 'gemini', 'model': 'model-a', 'key': 'user-secret'})
    async def embed(texts, purpose, api_key):
        assert api_key == 'user-secret'
        return [[0.1]]
    monkeypatch.setattr(embeddings, '_embed_gemini', embed)
    assert await embeddings.embed_texts(['hello']) == [[0.1]]
    monkeypatch.setattr(commerce, 'provider_route', lambda purpose: {'provider': 'gemini', 'model': 'other', 'key': 'user-secret'})
    with pytest.raises(commerce.CommerceError) as error:
        await embeddings.embed_texts(['hello'])
    assert error.value.code == 'EMBEDDING_MIGRATION_REQUIRED'
