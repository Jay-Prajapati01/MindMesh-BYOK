import pytest
from app.services import commerce


def test_published_pricing_matches_specification():
    plans = {plan['key']: plan for plan in commerce.plan_catalog()}
    assert set(plans) == {'free', 'pro'}
    assert plans['pro']['price_paise'] == 19900
    assert list(plans['free']['limits'].values()) == [3, 5, 5, 10, 3, 10, 50, 25]
    assert list(plans['pro']['limits'].values()) == [20, 30, 30, 50, 20, 60, 500, 200]


def test_missing_provider_rejected_before_usage(monkeypatch):
    monkeypatch.setattr(commerce, 'provider_route', lambda purpose: (_ for _ in ()).throw(commerce.CommerceError('MISSING_KEY', 'missing')))
    monkeypatch.setattr(commerce, 'entitlement', lambda: pytest.fail('must not consume allowance'))
    with pytest.raises(commerce.CommerceError) as error:
        commerce.reserve('instagram')
    assert error.value.code == 'BYOK_REQUIRED'
    assert 'llm' in str(error.value)


def test_local_allowance_and_idempotency(tmp_path, monkeypatch):
    monkeypatch.setattr(commerce, '_local_path', lambda: tmp_path / 'commerce.json')
    monkeypatch.setattr(commerce, 'cloud', lambda: False)
    monkeypatch.setattr(commerce, 'require_feature_providers', lambda feature: None)
    monkeypatch.setattr(commerce, 'entitlement', lambda: {'effective_plan': 'free', 'role': 'member'})
    monkeypatch.setattr(commerce, 'provider_mode', lambda: 'byok')
    commerce.reserve('youtube', 'same')
    commerce.reserve('youtube', 'same')
    commerce.reserve('youtube', 'second')
    commerce.reserve('youtube', 'third')
    with pytest.raises(commerce.CommerceError) as error:
        commerce.reserve('youtube', 'fourth')
    assert error.value.code == 'QUOTA_EXCEEDED'
    assert commerce._local()['usage'][commerce._period()]['youtube'] == 3


def test_each_feature_declares_required_capabilities():
    assert commerce.FEATURE_CAPABILITIES['instagram'] == ('llm', 'embeddings', 'transcription')
    assert commerce.FEATURE_CAPABILITIES['search'] == ('embeddings',)
    assert commerce.FEATURE_CAPABILITIES['compare'] == ('llm',)
