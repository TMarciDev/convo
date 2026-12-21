"""The main graph's state, and the resources its nodes use (passed as the graph's runtime context)."""

import operator
from dataclasses import dataclass
from typing import Annotated, Literal, NotRequired, TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool

from backend.history import Message

Route = Literal["out_of_scope", "single", "multi_part"]


@dataclass
class Resources:
	"""Built from the serving config for each question; tests pass fakes."""

	llm: BaseChatModel
	tools: list[BaseTool]  # search_ai_act, and calculate_max_fine if the run has reviewed entries
	settings: dict  # the serving config: its prompts, retries and limits


class GraphInput(TypedDict):
	question: str
	history: NotRequired[list[Message]]  # the conversation so far, already trimmed (see backend.history)


class GraphOutput(TypedDict):
	route: Route
	sub_questions: list[str]  # the question itself on the single route
	research: Annotated[list[dict], operator.add]  # per sub-question: question, calls (tool, args, content, artifact)
	answer: str  # markdown
	check: dict  # cited, unsupported, retries, retry


class GraphState(GraphInput, GraphOutput):
	"""Each node reads only what the nodes before it have written, and returns a dict of updates."""


class ResearchInput(TypedDict):
	"""What one research node gets: its sub-question."""

	question: str
