"""Calling the AI model, with a time limit and readable failures.

Every OpenAI call goes through ``ask_for_json``. It turns each way the call
can fail into an ``ApiError`` with a student-safe message, and logs only
timing and token counts, never the prompt or the reply (both contain the
student's details).
"""

from __future__ import annotations

import json
import logging
import os
import time

import openai

from collie import errors

log = logging.getLogger("collie.ai")

MODEL = os.getenv("COLLIE_MODEL", "gpt-4o-mini")
# Worst case per request: TIMEOUT x (1 + MAX_RETRIES). Keep it under the
# gunicorn worker timeout in the Dockerfile, or the worker is killed first.
TIMEOUT_SECONDS = float(os.getenv("OPENAI_TIMEOUT_SECONDS", "20"))
MAX_RETRIES = int(os.getenv("OPENAI_MAX_RETRIES", "1"))


def make_client() -> openai.OpenAI:
    return openai.OpenAI(timeout=TIMEOUT_SECONDS, max_retries=MAX_RETRIES)


def strip_code_fence(content: str) -> str:
    content = content.strip()
    if content.startswith("```json") and content.endswith("```"):
        return content[7:-3].strip()
    if content.startswith("```") and content.endswith("```"):
        return content[3:-3].strip()
    return content


def ask_for_json(client: openai.OpenAI, messages: list, *, temperature: float, max_tokens: int,
                 purpose: str) -> dict:
    """Send ``messages`` and return the model's reply parsed as a JSON object.

    Raises ``ApiError`` on timeout, provider failure or an unreadable reply.
    """
    started = time.monotonic()
    try:
        response = client.chat.completions.create(
            model=MODEL, messages=messages, temperature=temperature, max_tokens=max_tokens,
        )
    except openai.APITimeoutError:
        _log_failure(purpose, started, "timeout")
        raise errors.AI_TIMEOUT_ERROR from None
    except openai.RateLimitError:
        _log_failure(purpose, started, "rate_limited")
        raise errors.AI_BUSY_ERROR from None
    except openai.OpenAIError as e:
        _log_failure(purpose, started, type(e).__name__)
        raise errors.AI_UNAVAILABLE_ERROR from None

    usage = getattr(response, "usage", None)
    log.info("ai call finished", extra={"fields": {
        "purpose": purpose,
        "ai_ms": round((time.monotonic() - started) * 1000),
        "prompt_tokens": getattr(usage, "prompt_tokens", None),
        "completion_tokens": getattr(usage, "completion_tokens", None),
    }})

    content = strip_code_fence(response.choices[0].message.content or "")
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        log.warning("ai reply was not JSON", extra={"fields": {"purpose": purpose, "reply_chars": len(content)}})
        raise errors.AI_BAD_RESPONSE_ERROR from None
    if not isinstance(parsed, dict):
        log.warning("ai reply was not an object", extra={"fields": {"purpose": purpose}})
        raise errors.AI_BAD_RESPONSE_ERROR
    return parsed


def _log_failure(purpose: str, started: float, reason: str) -> None:
    log.warning("ai call failed", extra={"fields": {
        "purpose": purpose, "reason": reason, "ai_ms": round((time.monotonic() - started) * 1000),
    }})
