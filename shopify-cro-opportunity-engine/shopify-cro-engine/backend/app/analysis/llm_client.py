"""
Provider-agnostic structured-output client. Each provider implements
`generate(system, user, schema_model) -> instance of schema_model`, using
whatever structured-output mechanism that provider supports natively:

- Anthropic: forced tool use (the model must call a tool whose input_schema
  matches our pydantic model - the most reliable structured-output path
  for Claude).
- OpenAI: JSON mode (response_format=json_object) + strict prompt
  instructions + pydantic validation, with one retry that feeds the
  validation error back to the model if parsing fails.
- Gemini: response_mime_type="application/json" with a response_schema.

Swap providers by changing LLM_PROVIDER in .env - nothing else in the
codebase needs to change since audit_engine.py only talks to this module.
"""
from __future__ import annotations

import json
from typing import Type, TypeVar

from pydantic import BaseModel, ValidationError

from app.config import Settings

T = TypeVar("T", bound=BaseModel)


class LLMProvider:
    async def generate(self, system: str, user: str, schema_model: Type[T]) -> T:
        raise NotImplementedError


def _pydantic_to_json_schema(model: Type[BaseModel]) -> dict:
    schema = model.model_json_schema()
    schema.pop("title", None)
    return schema


def _inline_and_uppercase_schema(model: Type[BaseModel]) -> dict:
    """Fully resolves $ref/$defs into a single self-contained schema dict and
    upper-cases `type` values (e.g. "object" -> "OBJECT") to match Gemini's
    expected schema format.

    This exists because older versions of the google-genai SDK (<=0.3.x)
    convert a pydantic model to Gemini's Schema format via a helper that
    strips `title` and upper-cases `type`, but does NOT resolve `$ref`
    pointers into `$defs` first. Any schema with a nested submodel - which
    is every schema in this file, since each wraps a `list[SomeSubModel]` -
    ends up with a literal `$ref`/`$defs` in the payload, and the SDK's own
    (strict, extra="forbid") Schema pydantic model then rejects those keys
    with "Extra inputs are not permitted". Building the dict ourselves and
    passing it straight through (t_schema passes dicts through unmodified)
    sidesteps the buggy conversion path entirely, regardless of which
    google-genai version is installed.

    IMPORTANT: this recursion is schema-aware, not a blind dict walk. JSON
    Schema uses "title" for two unrelated purposes depending on position:
    metadata on a schema node (safe to drop) vs. a property NAME inside a
    "properties" map (e.g. our OpportunityLLM model has a field literally
    called `title`). An earlier version of this function stripped every
    dict key called "title" unconditionally, which deleted the `title`
    *property* itself while leaving it listed in `required` - producing a
    schema where `required` referenced a property that no longer existed
    ("property is not defined" from Gemini's API). The fix: only treat
    "properties" values as name->schema maps (recurse into values, never
    touch the keys), and only strip/upper-case "title"/"type" when we're
    looking at an actual schema node, not a properties map.
    """
    raw = model.model_json_schema()
    defs = raw.pop("$defs", {})

    def resolve_schema(node):
        if not isinstance(node, dict):
            return node

        if "$ref" in node:
            ref_name = node["$ref"].split("/")[-1]
            resolved = resolve_schema(defs[ref_name])
            overrides = {k: v for k, v in node.items() if k != "$ref"}
            return {**resolved, **overrides}

        cleaned = {}
        for key, value in node.items():
            if key == "title":
                continue  # schema-node metadata only reached here, safe to drop
            elif key == "type" and isinstance(value, str):
                cleaned[key] = value.upper()
            elif key == "properties" and isinstance(value, dict):
                # keys here are field NAMES (e.g. "title", "type" are valid
                # field names) - never strip/rewrite the keys, only resolve
                # each field's own schema
                cleaned[key] = {name: resolve_schema(sub) for name, sub in value.items()}
            elif key == "items":
                cleaned[key] = resolve_schema(value)
            elif key in ("anyOf", "allOf", "oneOf") and isinstance(value, list):
                cleaned[key] = [resolve_schema(item) for item in value]
            elif key in ("required", "enum"):
                cleaned[key] = value  # plain list of strings/literals, leave untouched
            else:
                cleaned[key] = value
        return cleaned

    return resolve_schema(raw)


class AnthropicProvider(LLMProvider):
    def __init__(self, settings: Settings):
        import anthropic  # local import so the package is only required if this provider is used

        self.client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
        self.model = settings.anthropic_model

    async def generate(self, system: str, user: str, schema_model: Type[T]) -> T:
        tool_name = f"emit_{schema_model.__name__.lower()}"
        tool = {
            "name": tool_name,
            "description": f"Emit the result as structured data matching the {schema_model.__name__} schema.",
            "input_schema": _pydantic_to_json_schema(schema_model),
        }
        response = await self.client.messages.create(
            model=self.model,
            max_tokens=8000,
            system=system,
            tools=[tool],
            tool_choice={"type": "tool", "name": tool_name},
            messages=[{"role": "user", "content": user}],
        )
        for block in response.content:
            if block.type == "tool_use" and block.name == tool_name:
                return schema_model.model_validate(block.input)
        raise RuntimeError("Anthropic response did not include the expected tool_use block")


class OpenAIProvider(LLMProvider):
    def __init__(self, settings: Settings):
        import openai  # local import

        self.client = openai.AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model

    async def generate(self, system: str, user: str, schema_model: Type[T]) -> T:
        schema_hint = json.dumps(_pydantic_to_json_schema(schema_model))
        messages = [
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": (
                    f"{user}\n\nRespond with ONLY a single JSON object matching this JSON schema "
                    f"(no markdown fences, no commentary):\n{schema_hint}"
                ),
            },
        ]
        last_error = None
        for attempt in range(2):
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                response_format={"type": "json_object"},
                temperature=0.3,
            )
            raw = response.choices[0].message.content
            try:
                return schema_model.model_validate_json(raw)
            except (ValidationError, json.JSONDecodeError) as exc:
                last_error = exc
                messages.append({"role": "assistant", "content": raw})
                messages.append(
                    {"role": "user", "content": f"That response failed schema validation: {exc}. Return corrected JSON only."}
                )
        raise RuntimeError(f"OpenAI response failed schema validation after retry: {last_error}")


class GeminiProvider(LLMProvider):
    def __init__(self, settings: Settings):
        from google import genai  # local import

        self.client = genai.Client(api_key=settings.gemini_api_key)
        self.model = settings.gemini_model

    async def generate(self, system: str, user: str, schema_model: Type[T]) -> T:
        from google.genai import types  # local import

        # Pass a fully-inlined dict, not the raw pydantic class - see
        # _inline_and_uppercase_schema's docstring for why.
        schema_dict = _inline_and_uppercase_schema(schema_model)

        response = await self.client.aio.models.generate_content(
            model=self.model,
            contents=user,
            config=types.GenerateContentConfig(
                system_instruction=system,
                response_mime_type="application/json",
                response_schema=schema_dict,
                temperature=0.3,
            ),
        )
        return schema_model.model_validate_json(response.text)


def get_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "anthropic":
        return AnthropicProvider(settings)
    if settings.llm_provider == "openai":
        return OpenAIProvider(settings)
    if settings.llm_provider == "gemini":
        return GeminiProvider(settings)
    raise ValueError(f"Unknown LLM_PROVIDER: {settings.llm_provider}")
