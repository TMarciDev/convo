import logging

from langgraph.runtime import Runtime
from pydantic import BaseModel

from backend.graph.prompts import ask_structured
from backend.graph.state import GraphResources, GraphState

logger = logging.getLogger(__name__)


class SubQuestions(BaseModel):
	"""The parts of a question, each answerable on its own."""

	sub_questions: list[str]


def decompose(state: GraphState, runtime: Runtime[GraphResources]) -> dict:
	"""Split the question into at most `max_sub_questions` sub-questions; the question itself if the LLM finds none."""
	context = runtime.context
	limit = context.settings["max_sub_questions"]
	result = ask_structured(SubQuestions, context.settings["prompts"]["decompose"], {
		"question": state["question"], "max_sub_questions": limit,
	}, context)
	written = [question.strip() for question in result.sub_questions if question.strip()]
	logger.info("Decomposed into %d sub-questions (keeping at most %d): %s", len(written), limit, written)
	return {"sub_questions": written[:limit] or [state["question"]]}
