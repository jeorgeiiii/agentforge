"""Native Claude support (platform gap 8a): AI blocks and agents call Claude through the official Anthropic SDK.

The rest of the worker speaks one message format (OpenAI-style chat completions). For a saved key with
"provider": "anthropic" this adapter translates both ways:

  request   system messages -> top-level system; tool results -> tool_result blocks (grouped into one user turn);
            tools -> Claude tool definitions; "JSON only" -> a system instruction. temperature / top_p are not sent
            (current Claude models reject them); thinking is left to the model (adaptive by default).
  response  text + tool_use blocks -> content + tool_calls; usage -> input/output tokens; stop_reason mapped.
            Claude's own content blocks (thinking, tool_use ...) travel with the message as "_anthropic_content" and
            are sent back UNCHANGED on the next turn, as the API requires for tool loops.
  safety    refusals: Claude Opus 5.5 / Sonnet 5.5 / Opus 5 / Fable 5.x requests ask for the server-side fallback
            ("default"), so a declined request is retried on a fallback model in the same call; a final refusal is
            returned as a clear message, never as an empty answer.
Rate limits / server errors are raised as retryable (Temporal retries); bad requests are not retried.
"""

from __future__ import annotations

from typing import Any

from agentforge_core.claude_format import (DEFAULT_MAX_TOKENS, DEFAULT_MODEL, FALLBACK_BETA,  # noqa: F401
                                         FALLBACK_MODELS, JSON_ONLY, MAX_TOKENS_CAP, STOP_REASONS, from_claude,
                                         is_claude_key, to_claude)

class RetryableClaudeError(RuntimeError):
    """Rate limit, overload, server or connection error - safe to retry."""


async def chat(api_key: str, base_url: str | None, body: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """One Claude call through the official SDK. Raises RetryableClaudeError (retry) or ValueError (don't)."""
    import anthropic

    params = to_claude(body)
    root = (base_url or "").rstrip("/")
    root = root[:-3] if root.endswith("/v1") else root
    client = anthropic.AsyncAnthropic(api_key=api_key, base_url=root or None, max_retries=2, timeout=120.0)
    try:
        message = await client.beta.messages.create(**params)
    except (anthropic.RateLimitError, anthropic.InternalServerError, anthropic.APIConnectionError,
            anthropic.APITimeoutError) as error:
        raise RetryableClaudeError(f"Claude is busy or unreachable ({type(error).__name__}); trying again.") from error
    except anthropic.AuthenticationError as error:
        raise ValueError("Claude refused the API key - check the saved key on the Saved keys page.") from error
    except anthropic.BadRequestError as error:
        raise ValueError(f"Claude rejected the request: {str(error)[:300]}") from error
    except anthropic.APIStatusError as error:
        if error.status_code >= 500 or error.status_code == 429:
            raise RetryableClaudeError(f"Claude returned {error.status_code}; trying again.") from error
        raise ValueError(f"Claude returned {error.status_code}: {str(error)[:300]}") from error
    finally:
        await client.close()
    return from_claude(message.model_dump(mode="json"), params["model"])
