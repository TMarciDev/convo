import logging

from langchain_core.prompts import ChatPromptTemplate
from langgraph.runtime import Runtime

from backend.graph.state import GraphState, Resources
from backend.history import format_history

logger = logging.getLogger(__name__)


def refuse(state: GraphState, runtime: Runtime[Resources]) -> dict:
	"""The reply to a message that is not about the AI Act (a greeting, thanks, an off-topic question), written by the LLM
	with the conversation, so it fits the message instead of repeating one text. It answers nothing off-topic."""
	context = runtime.context
	logger.info("Out of scope: writing a refusal")
	messages = ChatPromptTemplate.from_template(context.settings["prompts"]["refuse"]).invoke(
		{"question": state["question"], "history": format_history(state.get("history", []), context.settings["templates"])}
	).to_messages()
	return {"answer": context.llm.invoke(messages).text}
