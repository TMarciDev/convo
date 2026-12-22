import logging

from langgraph.runtime import Runtime
from pydantic import BaseModel

from backend.graph.prompts import ask_structured, history_text
from backend.graph.state import GraphResources, GraphState

logger = logging.getLogger(__name__)


class Analysis(BaseModel):
	"""Whether the question is about the AI Act, and whether it has several independent parts."""

	in_scope: bool
	multi_part: bool


def analyse(state: GraphState, runtime: Runtime[GraphResources]) -> dict:
	"""Route the question: out of scope, a single question, or one with several parts."""
	context = runtime.context
	logger.info("Analysing the question: %s", state["question"])
	result = ask_structured(Analysis, context.settings["prompts"]["analyse"], {
		"question": state["question"], "history": history_text(state, context.settings["templates"]),
	}, context)
	logger.info("Analysis: in scope %s, multi-part %s", result.in_scope, result.multi_part)
	if not result.in_scope:
		return {"route": "out_of_scope"}
	if result.multi_part:
		return {"route": "multi_part"}
	return {"route": "single", "sub_questions": [state["question"]]}
