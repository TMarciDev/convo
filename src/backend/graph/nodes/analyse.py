from langchain_core.prompts import ChatPromptTemplate
from langgraph.runtime import Runtime
from pydantic import BaseModel

from backend.graph.state import GraphState, Resources
from shared.schema_texts import described


class Analysis(BaseModel):
	"""Whether the question is about the AI Act, and whether it has several independent parts."""

	in_scope: bool
	multi_part: bool


def analyse(state: GraphState, runtime: Runtime[Resources]) -> dict:
	"""Route the question: out of scope, a single question, or one with several parts."""
	context = runtime.context
	schema = described(Analysis, context.settings["schemas"])  # the field descriptions are in the serving config
	chain = ChatPromptTemplate.from_template(context.settings["prompts"]["analyse"]) | context.llm.with_structured_output(schema)
	result = chain.invoke({"question": state["question"]})
	assert isinstance(result, Analysis)
	if not result.in_scope:
		return {"route": "out_of_scope"}
	if result.multi_part:
		return {"route": "multi_part"}
	return {"route": "single", "sub_questions": [state["question"]]}
