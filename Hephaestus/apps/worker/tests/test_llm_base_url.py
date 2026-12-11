"""Review finding M1: a block must not be able to send a saved model key to a server of its choosing."""
import pytest

from activities import resolve_llm_base_url


def test_key_base_url_wins_and_block_cannot_redirect():
    key = {"api_key": "sk-test", "base_url": "https://api.groq.com/openai/v1"}
    assert resolve_llm_base_url(None, key) == "https://api.groq.com/openai/v1"
    assert resolve_llm_base_url("https://api.groq.com/openai/v1/", key) == "https://api.groq.com/openai/v1"
    with pytest.raises(ValueError, match="different server"):
        resolve_llm_base_url("https://attacker.example/v1", key)


def test_block_url_only_for_known_model_hosts(monkeypatch):
    key = {"api_key": "sk-test"}
    assert resolve_llm_base_url(None, key) == "https://api.openai.com/v1"
    assert resolve_llm_base_url("https://api.groq.com/openai/v1", key) == "https://api.groq.com/openai/v1"
    assert resolve_llm_base_url("https://acme.openai.azure.com/openai/v1", key).startswith("https://acme.openai.azure.com")
    with pytest.raises(ValueError, match="not allowed"):
        resolve_llm_base_url("https://attacker.example/v1", key)
    monkeypatch.setenv("LLM_ALLOWED_HOSTS", "llm.internal.example")
    assert resolve_llm_base_url("https://llm.internal.example/v1", key) == "https://llm.internal.example/v1"
