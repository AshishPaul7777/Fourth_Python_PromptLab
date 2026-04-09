from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from dataclasses import dataclass
from typing import Any

import google.generativeai as genai


class GeminiServiceError(Exception):
    """Raised when a Gemini request fails in a user-facing way."""


@dataclass(slots=True)
class GeminiResult:
    prompt_text: str
    response_text: str
    input_tokens: int
    output_tokens: int
    latency_ms: int


class GeminiClient:
    def __init__(self, api_key: str, model_name: str, request_timeout_seconds: int = 30) -> None:
        self.model_name = model_name
        self.request_timeout_seconds = request_timeout_seconds
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(model_name=model_name)

    def generate_content(
        self,
        prompt_text: str,
        temperature: float = 0.3,
        max_output_tokens: int = 512,
    ) -> GeminiResult:
        start_time = time.perf_counter()

        def _request() -> Any:
            return self.model.generate_content(
                prompt_text,
                generation_config=genai.types.GenerationConfig(
                    temperature=temperature,
                    max_output_tokens=max_output_tokens,
                ),
            )

        try:
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(_request)
                response = future.result(timeout=self.request_timeout_seconds)
        except FuturesTimeoutError as exc:
            raise GeminiServiceError(
                "The Gemini request timed out. Try again with a shorter input or retry in a few seconds."
            ) from exc
        except Exception as exc:
            message = str(exc).lower()
            if "timeout" in message or "deadline" in message:
                raise GeminiServiceError(
                    "The Gemini API did not respond in time. Please retry in a moment."
                ) from exc
            raise GeminiServiceError(f"Gemini API error: {exc}") from exc

        latency_ms = int((time.perf_counter() - start_time) * 1000)
        usage = getattr(response, "usage_metadata", None)

        input_tokens = getattr(usage, "prompt_token_count", 0) or 0
        output_tokens = getattr(usage, "candidates_token_count", 0) or 0

        response_text = getattr(response, "text", "") or ""
        if not response_text.strip():
            raise GeminiServiceError("Gemini returned an empty response. Please retry.")

        return GeminiResult(
            prompt_text=prompt_text,
            response_text=response_text.strip(),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=latency_ms,
        )
