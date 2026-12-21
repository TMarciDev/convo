import logging

from langchain_core.prompts import ChatPromptTemplate
from langgraph.runtime import Runtime
from pydantic import BaseModel

from backend.graph.state import GraphState, Resources
from backend.history import format_history
from shared.schema_texts import described

logger = logging.getLogger(__name__)


class Analysis(BaseModel):
	"""Whether the question is about the AI Act, and whether it has several independent parts."""

	in_scope: bool
	multi_part: bool


def analyse(state: GraphState, runtime: Runtime[Resources]) -> dict:
	"""Route the question: out of scope, a single question, or one with several parts."""
	context = runtime.context
	logger.info("Analysing the question: %s", state["question"])
	schema = described(Analysis, context.settings["schemas"])  # the field descriptions are in the serving config
	chain = ChatPromptTemplate.from_template(context.settings["prompts"]["analyse"]) | context.llm.with_structured_output(schema)
	result = chain.invoke({"question": state["question"], "history": format_history(state.get("history", []), context.settings["templates"])})
	assert isinstance(result, Analysis)
	logger.info("Analysis: in scope %s, multi-part %s", result.in_scope, result.multi_part)
	if not result.in_scope:
		return {"route": "out_of_scope"}
	if result.multi_part:
		return {"route": "multi_part"}
	return {"route": "single", "sub_questions": [state["question"]]}
