import base64
from types import SimpleNamespace
from unittest.mock import Mock

from leoai.ai.providers import (
    OpenAICompatibleProvider,
    create_provider_adapter,
    google_response_schema,
)


def test_provider_factory_uses_shared_openai_compatible_adapter():
    client = object()
    assert isinstance(create_provider_adapter("openai", client), OpenAICompatibleProvider)
    assert isinstance(create_provider_adapter("openrouter", client), OpenAICompatibleProvider)


def test_provider_factory_rejects_unknown_provider():
    try:
        create_provider_adapter("unknown", object())
    except ValueError as exc:
        assert "Unsupported AI provider" in str(exc)
    else:
        raise AssertionError("Unknown provider should fail fast")


def test_google_schema_conversion_preserves_nullable_types_and_removes_unsupported_field():
    schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "name": {"type": "string"},
            "optional": {"type": ["string", "null"]},
        },
    }
    assert google_response_schema(schema) == {
        "type": "OBJECT",
        "properties": {
            "name": {"type": "STRING"},
            "optional": {"type": "STRING", "nullable": True},
        },
    }


def test_openai_compatible_adapter_builds_json_and_multimodal_request():
    completion = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content='{"ok": true}'))]
    )
    client = SimpleNamespace(chat=SimpleNamespace(
        completions=SimpleNamespace(create=Mock(return_value=completion))
    ))
    adapter = OpenAICompatibleProvider(client)

    result = adapter.generate(
        model="test-model",
        prompt="Read this image",
        temperature=0.2,
        json_schema={"type": "object", "properties": {"ok": {"type": "boolean"}}},
        image_bytes=b"image-bytes",
        max_output_tokens=123,
        system_instruction="Return structured output",
    )

    assert result == '{"ok": true}'
    request = client.chat.completions.create.call_args.kwargs
    assert request["model"] == "test-model"
    assert request["response_format"] == {"type": "json_object"}
    assert request["max_tokens"] == 123
    assert request["messages"][0] == {
        "role": "system", "content": "Return structured output"
    }
    image_url = request["messages"][1]["content"][1]["image_url"]["url"]
    assert image_url == "data:image/jpeg;base64," + base64.b64encode(b"image-bytes").decode("ascii")
    assert "Return a JSON object conforming to this schema" in request["messages"][1]["content"][0]["text"]
