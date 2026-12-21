"""A tool's input schema, with the argument descriptions from the serving config's `tools.<name>.args`."""

from typing import Any

from pydantic import BaseModel, Field, create_model


def arguments(name: str, fields: dict[str, tuple[Any, Any]], texts: dict) -> type[BaseModel]:
	"""`fields`: per argument, its type and default (... if required). An argument the config leaves out gets no description."""
	described: dict[str, Any] = {
		field: (annotation, Field(default, description=texts.get("args", {}).get(field)))
		for field, (annotation, default) in fields.items()
	}
	return create_model(name, **described)
