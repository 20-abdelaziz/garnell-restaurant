"""The one place that talks to the AI service.

Google Gemini's free plan is the default. Any service with an OpenAI-style API works
(Groq, or Ollama on your own computer): change AI_BASE_URL, AI_MODEL and AI_API_KEY.
"""

import json
import logging

import openai
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger(__name__)

OFF_KEY = "ai:unavailable"


class Unavailable(Exception):
    """The AI can't answer right now, so the caller should use its fallback."""


def is_on():
    return bool(settings.AI_ASSISTANT and settings.AI_API_KEY)


def _count_call():
    key = f"ai:calls:{timezone.localdate():%Y%m%d}"
    cache.add(key, 0, 86400)
    if cache.incr(key) > settings.AI_DAILY_LIMIT:
        raise Unavailable("daily limit reached")


def _pause(seconds, reason, error):
    """Stop asking for a while, so visitors don't wait for calls that will fail."""
    logger.warning("AI paused for %s s, %s: %s", seconds, reason, error)
    cache.set(OFF_KEY, reason, seconds)
    raise Unavailable(reason) from error


def ask_json(system, messages, schema, *, max_tokens=4000, timeout=20.0):
    """Send a request and return the reply as a dict that has every key ``schema`` requires."""
    if not is_on():
        raise Unavailable("no API key is set")
    if reason := cache.get(OFF_KEY):
        raise Unavailable(reason)
    _count_call()
    client = openai.OpenAI(
        api_key=settings.AI_API_KEY,
        base_url=settings.AI_BASE_URL,
        timeout=timeout,
        max_retries=1,
    )
    try:
        response = client.chat.completions.create(
            model=settings.AI_MODEL,
            max_tokens=max_tokens,
            messages=[{"role": "system", "content": system}, *messages],
            response_format={
                "type": "json_schema",
                "json_schema": {"name": "reply", "strict": True, "schema": schema},
            },
        )
    except openai.RateLimitError as error:
        _pause(60, "the free limit is used up for now", error)
    except openai.APIStatusError as error:
        # A wrong key or model name fails the same way every time.
        _pause(300 if error.status_code < 500 else 30, "the service refused the request", error)
    except openai.OpenAIError as error:
        _pause(30, "the service can't be reached", error)

    choice = response.choices[0] if response.choices else None
    if choice is None or choice.finish_reason != "stop":
        raise Unavailable("incomplete reply")
    try:
        data = json.loads(choice.message.content or "")
    except ValueError as error:
        raise Unavailable("unreadable reply") from error
    # Not every service enforces the schema.
    if not isinstance(data, dict) or not set(schema["required"]) <= data.keys():
        raise Unavailable("unexpected reply")
    return data
