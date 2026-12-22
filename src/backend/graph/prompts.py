"""What several nodes put in their prompts, and their structured-output call."""

from typing import TypeVar

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel

from backend.graph.state import GraphResources, GraphState
from backend.history import format_history
from shared.schema_texts import described

Model = TypeVar("Model", bound=BaseModel)


def history_text(state: GraphState, templates: dict) -> str:
	"""The conversation so far, for a prompt."""
	return format_history(state.get("history", []), templates)


def article_list(articles: list[str], templates: dict) -> str:
	"""Article numbers as the answer writes them, e.g. "5. cikk, 99. cikk"."""
	return ", ".join(templates["article"].format(article=article) for article in articles)


def ask_structured(model: type[Model], prompt: str, values: dict, context: GraphResources) -> Model:
	"""The prompt's answer as `model`, whose descriptions are the serving config's `schemas`."""
	chain = ChatPromptTemplate.from_template(prompt) | context.llm.with_structured_output(
		described(model, context.settings["schemas"])
	)
	result = chain.invoke(values)
	assert isinstance(result, model)
	return result
