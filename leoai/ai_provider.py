"""Provider-specific request adapters for the provider-neutral AI client.

The rest of LeoAI depends on the small `AIProviderAdapter` contract rather
than branching on vendor SDKs. Adapters intentionally do not swallow errors;
AIClient owns the existing fallback/error policy.
"""
from __future__ import annotations

import base64
import json
from typing import Any, Protocol


class AIProviderAdapter(Protocol):
    """Common contract implemented by every text-generation provider."""

    def generate(
        self,
        *,
        model: str,
        prompt: str,
        temperature: float,
        json_schema: Any = None,
        image_bytes: bytes | None = None,
        max_output_tokens: int | None = None,
        system_instruction: str | None = None,
    ) -> str:
        """Generate one response and return its text."""


def google_response_schema(schema: Any) -> Any:
    """Translate common JSON Schema types to Google GenAI schema types."""
    if not isinstance(schema, dict):
        return schema

    def sanitize(value: Any) -> Any:
        if isinstance(value, dict):
            result = {
                key: sanitize(item)
                for key, item in value.items()
                if key != "additionalProperties"
            }
            schema_type = result.get("type")
            if isinstance(schema_type, list):
                nullable = "null" in schema_type
                non_null_types = [item for item in schema_type if item != "null"]
                if len(non_null_types) == 1:
                    result["type"] = str(non_null_types[0]).upper()
                    if nullable:
                        result["nullable"] = True
            elif isinstance(schema_type, str):
                result["type"] = schema_type.upper()
            return result
        if isinstance(value, list):
            return [sanitize(item) for item in value]
        return value

    return sanitize(schema)


class GoogleAIProvider:
    """Adapter for the Google GenAI SDK."""

    def __init__(self, client: Any) -> None:
        self.client = client

    def generate(
        self,
        *,
        model: str,
        prompt: str,
        temperature: float,
        json_schema: Any = None,
        image_bytes: bytes | None = None,
        max_output_tokens: int | None = None,
        system_instruction: str | None = None,
    ) -> str:
        from google.genai import types

        config = types.GenerateContentConfig.model_validate({
            "temperature": temperature,
            "max_output_tokens": max_output_tokens,
            "response_mime_type": "application/json" if json_schema is not None else None,
            "response_schema": google_response_schema(json_schema),
            "system_instruction": system_instruction,
        })
        contents: str | list[Any] = prompt
        if image_bytes is not None:
            contents = [
                types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg"),
                prompt,
            ]
        response = self.client.models.generate_content(
            model=model,
            contents=contents,
            config=config,
        )
        return (response.text or "").strip()


class OpenAICompatibleProvider:
    """Adapter for OpenAI-compatible APIs, including OpenRouter."""

    def __init__(self, client: Any) -> None:
        self.client = client

    def generate(
        self,
        *,
        model: str,
        prompt: str,
        temperature: float,
        json_schema: Any = None,
        image_bytes: bytes | None = None,
        max_output_tokens: int | None = None,
        system_instruction: str | None = None,
    ) -> str:
        content: Any = prompt
        if image_bytes is not None:
            image_data = base64.b64encode(image_bytes).decode("ascii")
            content = [
                {"type": "text", "text": prompt},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{image_data}"},
                },
            ]

        if json_schema is not None:
            schema_data = (
                json_schema.model_dump(mode="json", exclude_none=True)
                if hasattr(json_schema, "model_dump")
                else json_schema
            )
            schema_prompt = (
                f"{prompt}\n\nReturn a JSON object conforming to this schema:\n"
                f"{json.dumps(schema_data, ensure_ascii=False)}"
            )
            if image_bytes is None:
                content = schema_prompt
            else:
                content[0]["text"] = schema_prompt

        messages = [{"role": "user", "content": content}]
        if system_instruction:
            messages.insert(0, {"role": "system", "content": system_instruction})

        request: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
        }
        if json_schema is not None:
            request["response_format"] = {"type": "json_object"}
        if max_output_tokens is not None:
            request["max_tokens"] = max_output_tokens

        response = self.client.chat.completions.create(**request)
        return (response.choices[0].message.content or "").strip()


_PROVIDER_ADAPTERS = {
    "google": GoogleAIProvider,
    "openai": OpenAICompatibleProvider,
    "openrouter": OpenAICompatibleProvider,
}


def create_provider_adapter(provider: str, client: Any) -> AIProviderAdapter:
    """Create the adapter registered for a configured provider."""
    try:
        adapter_type = _PROVIDER_ADAPTERS[provider]
    except KeyError as exc:
        raise ValueError(f"Unsupported AI provider '{provider}'.") from exc
    return adapter_type(client)
