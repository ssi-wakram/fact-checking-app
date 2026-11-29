import json
import re
from functools import lru_cache
from typing import Any, Dict, List, Optional, Type, TypeVar

from openai import AsyncOpenAI
from pydantic import BaseModel, ValidationError

from app.config import Settings, get_settings
from app.tools.llm_errors import (
    LLMConfigurationError,
    LLMResponseError,
    map_openai_exception,
)

T = TypeVar("T", bound=BaseModel)

_JSON_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


class LLMService:
    def __init__(self, settings: Settings, client: Optional[AsyncOpenAI] = None) -> None:
        self._settings = settings
        self._client = client

    def _ensure_configured(self) -> None:
        if not (
            self._settings.litellm_api_key
            and self._settings.litellm_base_url
            and self._settings.litellm_model
        ):
            raise LLMConfigurationError(
                "Set LITELLM_API_KEY, LITELLM_BASE_URL, and LITELLM_MODEL"
            )

    def _get_client(self) -> AsyncOpenAI:
        if self._client is not None:
            return self._client
        self._ensure_configured()
        return AsyncOpenAI(
            api_key=self._settings.litellm_api_key,
            base_url=self._settings.litellm_base_url,
            timeout=self._settings.llm_timeout_sec,
            max_retries=0,
        )

    @staticmethod
    def _strip_fences(content: str) -> str:
        text = content.strip()
        text = _JSON_FENCE.sub("", text).strip()
        return text

    @staticmethod
    def _schema_hint(model: Type[BaseModel]) -> str:
        return json.dumps(model.model_json_schema(), indent=2)

    async def complete_structured(
        self,
        *,
        system: str,
        user: str,
        response_model: Type[T],
        temperature: float = 0.1,
        repair_attempts: int = 1,
    ) -> T:
        self._ensure_configured()
        client = self._get_client()
        schema_hint = self._schema_hint(response_model)
        messages: List[Dict[str, str]] = [
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": f"{user}\n\nRespond with JSON only matching this schema:\n{schema_hint}",
            },
        ]

        last_error: Optional[Exception] = None
        attempts = 1 + max(0, repair_attempts)

        for attempt in range(attempts):
            try:
                response = await client.chat.completions.create(
                    model=self._settings.litellm_model,
                    messages=messages,
                    temperature=temperature,
                    response_format={"type": "json_object"},
                )
            except Exception as exc:
                raise map_openai_exception(exc) from exc

            raw = response.choices[0].message.content
            if not raw:
                raise LLMResponseError("Empty response from LiteLLM")

            try:
                data = json.loads(self._strip_fences(raw))
                return response_model.model_validate(data)
            except (json.JSONDecodeError, ValidationError) as exc:
                last_error = exc
                messages.append(
                    {
                        "role": "assistant",
                        "content": raw,
                    }
                )
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "Your JSON was invalid or did not match the schema. "
                            "Return corrected JSON only with no markdown."
                        ),
                    }
                )

        raise LLMResponseError(
            f"Failed to parse structured LLM output after {attempts} attempts: {last_error}"
        )


@lru_cache
def get_llm_service() -> LLMService:
    return LLMService(get_settings())