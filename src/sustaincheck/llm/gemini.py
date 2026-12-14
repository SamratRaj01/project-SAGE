from __future__ import annotations

import logging
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from sustaincheck.interfaces import LLMError

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class GeminiLLM:
    def __init__(self, model: str, api_key: str, timeout_s: int = 60) -> None:
        from google import genai
        from google.genai import types

        self._model = model
        # the SDK retries rate limits and server errors itself, with backoff
        self._client = genai.Client(
            api_key=api_key, http_options=types.HttpOptions(timeout=timeout_s * 1000)
        )

    @property
    def model(self) -> str:
        return self._model

    def complete(self, *, system: str, user: str, schema: type[T]) -> T:
        for _ in range(2):
            text = self._call(system, user, schema)
            try:
                return schema.model_validate_json(text)
            except ValidationError:
                logger.warning("%s returned output that doesn't fit the schema", self.model)
        raise LLMError(f"{self.model} did not answer in the expected format.")

    def _call(self, system: str, user: str, schema: type[BaseModel]) -> str:
        try:
            reply = self._client.interactions.create(
                model=self.model,
                system_instruction=system,
                input=user,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": schema.model_json_schema(),
                },
                store=False,  # the default keeps drafts on Google's servers for up to 55 days
            )
        except Exception as e:  # the SDK's error classes for this API are private
            raise LLMError(self._explain(e)) from e
        if reply.status != "completed":
            raise LLMError(f"{self.model} stopped before finishing ({reply.status}).")
        return reply.output_text or ""

    def _explain(self, e: Exception) -> str:
        # never the SDK's own message: it can echo the request, draft included
        status = getattr(e, "status_code", None)
        if status in (401, 403) or "API_KEY_INVALID" in str(e):
            return "Gemini rejected the API key. Check SUSTAINCHECK_LLM__API_KEY in .env."
        if status == 429:
            return "Gemini's usage limit was reached. Wait and try again, or check your quota."
        if status == 404:
            return f"Gemini has no model called '{self.model}'. Check llm.model in settings.yaml."
        return f"The Gemini call failed ({status or type(e).__name__})."
