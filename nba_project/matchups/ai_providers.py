import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

# Upstream LLM calls must never hang a gunicorn worker indefinitely.
REQUEST_TIMEOUT = 45
FRIENDLY_ERROR = "The AI analyst is unavailable right now. Please try again in a moment."


class BaseLLMProvider:
    def generate_text(self, prompt: str) -> str:
        raise NotImplementedError("Each provider must implement generate_text.")

    def _post(self, name, url, headers, payload, extract):
        """POST to the provider and return text. Raw provider errors are logged, never
        returned to the browser (they can echo request details such as keys)."""
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=REQUEST_TIMEOUT)
            if response.status_code == 200:
                return extract(response.json())
            logger.error("%s API error %s: %s", name, response.status_code, response.text[:500])
        except Exception:
            logger.exception("%s request failed", name)
        return FRIENDLY_ERROR


class GeminiProvider(BaseLLMProvider):
    def generate_text(self, prompt: str) -> str:
        api_key = getattr(settings, 'GEMINI_API_KEY', '')
        if not api_key:
            logger.error("GEMINI_API_KEY is not configured")
            return FRIENDLY_ERROR
        # Key goes in a header, not the URL query string: request exceptions include
        # the URL, so a key in the URL could end up in error messages and logs.
        return self._post(
            "Gemini",
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
            {'Content-Type': 'application/json', 'x-goog-api-key': api_key},
            {"contents": [{"parts": [{"text": prompt}]}]},
            lambda d: d['candidates'][0]['content']['parts'][0]['text'],
        )


class OpenAIProvider(BaseLLMProvider):
    def generate_text(self, prompt: str) -> str:
        api_key = getattr(settings, 'OPENAI_API_KEY', '')
        if not api_key:
            logger.error("OPENAI_API_KEY is not configured")
            return FRIENDLY_ERROR
        return self._post(
            "OpenAI",
            "https://api.openai.com/v1/chat/completions",
            {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            {"model": "gpt-4o-mini", "messages": [{"role": "user", "content": prompt}]},
            lambda d: d['choices'][0]['message']['content'],
        )


class ClaudeProvider(BaseLLMProvider):
    def generate_text(self, prompt: str) -> str:
        api_key = getattr(settings, 'CLAUDE_API_KEY', '')
        if not api_key:
            logger.error("CLAUDE_API_KEY is not configured")
            return FRIENDLY_ERROR
        return self._post(
            "Claude",
            "https://api.anthropic.com/v1/messages",
            {"content-type": "application/json", "x-api-key": api_key, "anthropic-version": "2023-06-01"},
            {
                "model": getattr(settings, 'CLAUDE_MODEL', 'claude-haiku-5-5'),
                "max_tokens": 1024,
                "messages": [{"role": "user", "content": prompt}],
            },
            lambda d: d['content'][0]['text'],
        )


def get_llm_provider() -> BaseLLMProvider:
    provider = getattr(settings, 'AI_PROVIDER', 'gemini').lower()
    if provider == 'gemini':
        return GeminiProvider()
    elif provider == 'openai':
        return OpenAIProvider()
    elif provider == 'claude':
        return ClaudeProvider()
    raise ValueError(f"Unknown AI Provider: {provider}")
