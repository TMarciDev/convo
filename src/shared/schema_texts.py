"""The descriptions of a structured-output schema, from a config: no text the LLM reads is in the code.

`texts` holds them by model name, then by field: {"Tier": {"description": ..., "fields": {"id": ...}}}.
A model or field the config leaves out gets no description; docstrings and Field descriptions in the code are dropped.
"""

import copy
from typing import TypeVar, cast

from pydantic import BaseModel

Model = TypeVar("Model", bound=BaseModel)


def with_texts(schema: dict, texts: dict) -> dict:
	"""A copy of a JSON schema with the descriptions in `texts`, for the models in it. A field the model lacks is an error."""
	schema = copy.deepcopy(schema)
	models = {schema["title"]: schema, **schema.get("$defs", {})}
	for name, model in models.items():
		text = texts.get(name) or {}
		properties = model.get("properties", {})
		unknown = set(text.get("fields", {})) - set(properties)
		if unknown:
			raise KeyError(f"{name} has no fields {', '.join(sorted(unknown))}")
		model.pop("description", None)
		if text.get("description"):
			model["description"] = text["description"]
		for field, schema_of_field in properties.items():
			schema_of_field.pop("description", None)
			if field in text.get("fields", {}):
				schema_of_field["description"] = text["fields"][field]
	return schema


def described(model: type[Model], texts: dict) -> type[Model]:
	"""The model, validating as before, whose JSON schema (what LangChain and the OpenAI client send) has the config's descriptions."""
	schema = with_texts(model.model_json_schema(), texts)

	def model_json_schema(cls, *args, **kwargs) -> dict:
		return schema

	namespace = {"model_json_schema": classmethod(model_json_schema), "__doc__": model.__doc__, "__module__": model.__module__}
	return cast(type[Model], type(model.__name__, (model,), namespace))
