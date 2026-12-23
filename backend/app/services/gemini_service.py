from typing import Any

import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.config import Settings, get_settings
from app.schemas import ExplanationMode, SupportedLanguage, UtilityAction
from app.services.prompts import (
    AIServiceError,
    GeneratedExplanation,
    build_system_instructions,
    parse_response_and_follow_ups,
)


class GeminiService:
    """Wrapper around the official google-genai SDK using the Interactions API."""

    _client_cache: dict[tuple[str, int], genai.Client] = {}

    def __init__(self, settings: Settings | None = None, client: genai.Client | None = None) -> None:
        self.settings = settings or get_settings()
        self._injected_client = client

    def _get_client(self) -> genai.Client:
        if self._injected_client is not None:
            return self._injected_client

        api_key = (self.settings.gemini_api_key or "").strip()
        if not api_key:
            raise AIServiceError(
                status_code=503,
                code="missing_api_key",
                message=(
                    "Gemini API key is not configured. Add GEMINI_API_KEY to backend/.env "
                    "and restart the backend server."
                ),
            )

        timeout_ms = int(self.settings.request_timeout_seconds * 1000)
        cache_key = (api_key, timeout_ms)
        cached = self._client_cache.get(cache_key)
        if cached is None:
            cached = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(timeout=timeout_ms),
            )
            self._client_cache[cache_key] = cached
        return cached

    def _map_api_error(self, exc: Exception, model: str) -> AIServiceError:
        if isinstance(exc, AIServiceError):
            return exc

        if isinstance(exc, (TimeoutError, httpx.TimeoutException)):
            return AIServiceError(
                status_code=504,
                code="timeout",
                message="The Gemini API request timed out. Please try again.",
            )

        if isinstance(exc, (ConnectionError, httpx.ConnectError)):
            return AIServiceError(
                status_code=503,
                code="connection_error",
                message="Unable to reach the Gemini API. Please check your network connection.",
            )

        if isinstance(exc, genai_errors.APIError):
            status_code = exc.code or 502
            msg_lower = (exc.message or str(exc)).lower()

            if status_code in (401, 403) or "api key" in msg_lower or "permission" in msg_lower:
                return AIServiceError(
                    status_code=401,
                    code="invalid_api_key",
                    message="Invalid or unauthorized Gemini API key. Please verify GEMINI_API_KEY in backend/.env.",
                )
            if status_code == 429 or "quota" in msg_lower or "resource_exhausted" in msg_lower:
                if "quota" in msg_lower or "billing" in msg_lower:
                    return AIServiceError(
                        status_code=402,
                        code="insufficient_quota",
                        message="Gemini API quota exceeded. Please check your Google AI quota and billing.",
                    )
                return AIServiceError(
                    status_code=429,
                    code="rate_limited",
                    message="Gemini API rate limit reached. Please wait a few seconds and try again.",
                )
            if status_code in (400, 404):
                return AIServiceError(
                    status_code=400,
                    code="invalid_request",
                    message=f"Gemini rejected the request for model '{model}': {exc.message or str(exc)}",
                )
            if status_code == 504:
                return AIServiceError(
                    status_code=504,
                    code="timeout",
                    message="The Gemini API request timed out. Please try again.",
                )
            return AIServiceError(
                status_code=502,
                code="gemini_api_error",
                message=f"Gemini API returned an error ({status_code}): {exc.message or str(exc)}",
            )

        return AIServiceError(
            status_code=502,
            code="gemini_api_error",
            message=f"Unexpected error contacting Gemini API: {exc}",
        )

    def _prepare_request(
        self,
        history: list[dict[str, str]],
        mode: ExplanationMode,
        language: SupportedLanguage,
        action: UtilityAction | None,
        include_follow_ups: bool,
    ) -> tuple[genai.Client, str, str, list[dict[str, Any]]]:
        if not history:
            raise AIServiceError(
                status_code=400,
                code="empty_input",
                message="Cannot generate a response for an empty conversation.",
            )

        client = self._get_client()
        model = self.settings.resolved_model
        instructions = build_system_instructions(
            mode=mode,
            language=language,
            action=action,
            include_follow_ups=include_follow_ups,
        )

        steps: list[dict[str, Any]] = []
        for item in history:
            content = (item.get("content") or "").strip()
            role = item.get("role")
            if not content:
                continue
            step_type = "user_input" if role == "user" else "model_output"
            steps.append(
                {
                    "type": step_type,
                    "content": [{"type": "text", "text": content}],
                }
            )

        return client, model, instructions, steps

    def generate_explanation(
        self,
        history: list[dict[str, str]],
        mode: ExplanationMode = "simple",
        language: SupportedLanguage = "English",
        action: UtilityAction | None = None,
        include_follow_ups: bool = True,
    ) -> GeneratedExplanation:
        """Call Gemini Interactions API with bounded conversation history and mode instructions."""
        client, model, instructions, steps = self._prepare_request(
            history, mode, language, action, include_follow_ups
        )

        try:
            interaction = client.interactions.create(
                model=model,
                system_instruction=instructions,
                input=steps,
                generation_config={"max_output_tokens": 1000},
                store=False,
            )
        except Exception as exc:
            raise self._map_api_error(exc, model) from exc

        raw_output = (getattr(interaction, "output_text", None) or "").strip()
        if not raw_output:
            raise AIServiceError(
                status_code=502,
                code="empty_response",
                message="Gemini returned an empty response. Please try regenerating.",
            )

        content, follow_ups = parse_response_and_follow_ups(raw_output)
        if not content:
            content = raw_output

        return GeneratedExplanation(
            content=content,
            follow_ups=follow_ups if include_follow_ups else [],
            model_used=model,
        )

    def stream_explanation(
        self,
        history: list[dict[str, str]],
        mode: ExplanationMode = "simple",
        language: SupportedLanguage = "English",
        action: UtilityAction | None = None,
        include_follow_ups: bool = True,
    ):
        """Yield ('delta', text) chunks in real time and finish with ('done', GeneratedExplanation)."""
        client, model, instructions, steps = self._prepare_request(
            history, mode, language, action, include_follow_ups
        )

        marker = "<<<FOLLOW_UPS>>>"
        guard_len = len(marker) - 1
        full_buffer = ""
        emitted_len = 0
        hit_marker = False

        try:
            stream = client.interactions.create(
                model=model,
                system_instruction=instructions,
                input=steps,
                generation_config={"max_output_tokens": 1000},
                store=False,
                stream=True,
            )

            for event in stream:
                event_type = getattr(event, "event_type", "")
                if event_type == "step.delta":
                    delta_obj = getattr(event, "delta", None)
                    if getattr(delta_obj, "type", "") == "text":
                        delta = getattr(delta_obj, "text", "") or ""
                        if not delta:
                            continue
                        full_buffer += delta

                        if not hit_marker:
                            marker_idx = full_buffer.find(marker)
                            if marker_idx != -1:
                                hit_marker = True
                                if marker_idx > emitted_len:
                                    chunk = full_buffer[emitted_len:marker_idx]
                                    emitted_len = marker_idx
                                    yield ("delta", chunk)
                            else:
                                safe_end = max(emitted_len, len(full_buffer) - guard_len)
                                if safe_end > emitted_len:
                                    chunk = full_buffer[emitted_len:safe_end]
                                    emitted_len = safe_end
                                    yield ("delta", chunk)
                elif event_type == "interaction.completed":
                    interaction_obj = getattr(event, "interaction", None)
                    if interaction_obj and getattr(interaction_obj, "status", "") == "failed":
                        err = getattr(interaction_obj, "error", None)
                        raise AIServiceError(502, "gemini_api_error", str(err or "Gemini interaction failed."))
        except Exception as exc:
            raise self._map_api_error(exc, model) from exc

        raw_output = full_buffer.strip()
        if not raw_output:
            raise AIServiceError(
                status_code=502,
                code="empty_response",
                message="Gemini returned an empty response. Please try regenerating.",
            )

        content, follow_ups = parse_response_and_follow_ups(raw_output)
        if not content:
            content = raw_output

        if not hit_marker and len(content) > emitted_len:
            yield ("delta", content[emitted_len:])

        yield (
            "done",
            GeneratedExplanation(
                content=content,
                follow_ups=follow_ups if include_follow_ups else [],
                model_used=model,
            ),
        )

    def generate_from_prompt(
        self,
        system_instruction: str,
        prompt: str,
        max_output_tokens: int = 1800,
    ) -> tuple[str, str]:
        """Run a single-turn grounded generation (used for PDF summarization & doc Q&A)."""
        client = self._get_client()
        model = self.settings.resolved_model
        try:
            interaction = client.interactions.create(
                model=model,
                system_instruction=system_instruction,
                input=prompt,
                generation_config={"max_output_tokens": max_output_tokens},
                store=False,
            )
        except Exception as exc:
            raise self._map_api_error(exc, model) from exc

        raw_output = (getattr(interaction, "output_text", None) or "").strip()
        if not raw_output:
            raise AIServiceError(
                status_code=502,
                code="empty_response",
                message="Gemini returned an empty response. Please try again.",
            )
        return raw_output, model

    def ocr_image_bytes(self, png_bytes: bytes, page_number: int) -> str:
        """Extract readable text from a scanned PDF page image using Gemini multimodal vision."""
        client = self._get_client()
        model = self.settings.resolved_model
        try:
            response = client.models.generate_content(
                model=model,
                contents=[
                    (
                        f"Transcribe all visible text, headings, lists, and tables from this scanned PDF page (Page {page_number}) "
                        "faithfully in reading order. Preserve paragraphs. Output ONLY the extracted text without commentary. "
                        "If the page has no readable text, return an empty string."
                    ),
                    types.Part.from_bytes(data=png_bytes, mime_type="image/png"),
                ],
                config=types.GenerateContentConfig(max_output_tokens=1500),
            )
        except Exception as exc:
            raise self._map_api_error(exc, model) from exc

        return (getattr(response, "text", None) or "").strip()
