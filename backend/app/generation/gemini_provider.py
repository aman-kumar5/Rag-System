"""Shared Google GenAI client with two-key rotation and safe failure handling."""

import logging
import threading

from google import genai
from google.genai import types

from app.config import settings

logger = logging.getLogger(__name__)


class GeminiProvider:
    def __init__(self):
        self.api_keys = settings.get_active_gemini_keys()
        self.model_name = settings.GEMINI_MODEL
        self.fallback_model_name = settings.GEMINI_FALLBACK_MODEL
        self._next_key_index = 0
        self._lock = threading.Lock()

    def generate(self, contents, response_mime_type: str | None = None):
        """Generate with round-robin key selection and fail over if a key errors."""
        if not self.api_keys:
            logger.warning("No Gemini API keys configured.")
            return None

        with self._lock:
            start_index = self._next_key_index
            self._next_key_index = (self._next_key_index + 1) % len(self.api_keys)

        models = [self.model_name]
        if self.fallback_model_name and self.fallback_model_name != self.model_name:
            models.append(self.fallback_model_name)

        for model_index, model_name in enumerate(models):
            for attempt in range(len(self.api_keys)):
                key_index = (start_index + attempt) % len(self.api_keys)
                try:
                    client = genai.Client(
                        api_key=self.api_keys[key_index],
                        http_options=types.HttpOptions(
                            timeout=settings.GEMINI_TIMEOUT_MS,
                            # The SDK's default retries can back off for minutes on
                            # 429/503. Fail fast; retry once via another model/key.
                            retry_options=types.HttpRetryOptions(attempts=1),
                        ),
                    )
                    config = (
                        types.GenerateContentConfig(response_mime_type=response_mime_type)
                        if response_mime_type else None
                    )
                    response = client.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=config,
                    )
                    if response and response.text:
                        with self._lock:
                            self._next_key_index = (key_index + 1) % len(self.api_keys)
                        if model_name != self.model_name:
                            logger.info("Gemini formatter succeeded using fallback model %s.", model_name)
                        return response
                    logger.warning("Gemini returned an empty response using key slot %d.", key_index + 1)
                except Exception as exc:
                    code = getattr(exc, "code", None)
                    logger.warning(
                        "Gemini request failed using model slot %d/key slot %d (%s, code=%s).",
                        model_index + 1,
                        key_index + 1,
                        type(exc).__name__,
                        code,
                    )
                    error_type = type(exc).__name__
                    if error_type in {"ConnectError", "ConnectTimeout"}:
                        return None
                    # A model-level overload applies to both keys; move directly
                    # to the lower-latency formatter fallback instead of burning
                    # the same primary model quota again.
                    if model_index == 0 and (
                        code in (408, 429, 500, 502, 503, 504)
                        or error_type in {"ReadTimeout", "TimeoutException"}
                    ):
                        break
        return None


gemini_provider = GeminiProvider()
