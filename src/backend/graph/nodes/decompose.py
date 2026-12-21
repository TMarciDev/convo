import logging

from langchain_core.prompts import ChatPromptTemplate
from langgraph.runtime import Runtime
from pydantic import BaseModel

from backend.graph.state import GraphState, Resources
from shared.schema_texts import described

logger = logging.getLogger(__name__)


class SubQuestions(BaseModel):
	"""The parts of a question, each answerable on its own."""

	sub_questions: list[str]


def decompose(state: GraphState, runtime: Runtime[Resources]) -> dict:
	"""Split the question into at most `max_sub_questions` sub-questions; the question itself if the LLM finds none."""
	context = runtime.context
	limit = context.settings["max_sub_questions"]
	schema = described(SubQuestions, context.settings["schemas"])  # the field descriptions are in the serving config
	chain = ChatPromptTemplate.from_template(context.settings["prompts"]["decompose"]) | context.llm.with_structured_output(schema)
	result = chain.invoke({"question": state["question"], "max_sub_questions": limit})
	assert isinstance(result, SubQuestions)
	written = [question.strip() for question in result.sub_questions if question.strip()]
	logger.info("Decomposed into %d sub-questions (keeping at most %d): %s", len(written), limit, written)
	return {"sub_questions": written[:limit] or [state["question"]]}
