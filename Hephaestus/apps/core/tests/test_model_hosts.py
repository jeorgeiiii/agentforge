"""Private AI models: only admin-approved addresses may be private/http, and they count as covered."""
from agentforge_core.model_hosts import is_private_model

CONFIG = "http://ollama:11434/v1, https://vllm.clinic.internal/v1"


def test_only_approved_private_model_servers_match():
    assert is_private_model("http://ollama:11434/v1", CONFIG)
    assert is_private_model("http://ollama:11434/v1/chat/completions", CONFIG)       # path below the approved one
    assert is_private_model("https://vllm.clinic.internal/v1/", CONFIG)
    assert not is_private_model("http://ollama:11435/v1", CONFIG)                     # other port
    assert not is_private_model("https://ollama:11434/v1", CONFIG)                    # other scheme
    assert not is_private_model("http://ollama:11434/v1evil", CONFIG)                 # path trick
    assert not is_private_model("http://ollama.attacker.com:11434/v1", CONFIG)        # other host
    assert not is_private_model("http://user:pw@ollama:11434/v1", CONFIG)             # credentials in the URL
    assert not is_private_model("http://169.254.169.254/latest", CONFIG)              # cloud metadata
    assert not is_private_model("http://ollama:11434/v1", "")                         # nothing approved
    assert not is_private_model("not a url", CONFIG)
