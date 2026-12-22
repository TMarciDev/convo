import logging

from langchain_core.messages import AIMessage
from langchain_core.prompts import ChatPromptTemplate
from langgraph.runtime import Runtime

from backend.graph.state import GraphResources, ResearchInput
from backend.records import ResearchRecord
from backend.tools.call import call_tool

logger = logging.getLogger(__name__)


def research(state: ResearchInput, runtime: Runtime[GraphResources]) -> dict:
	"""One round for one sub-question: the LLM chooses the tool calls, and each runs. The results go into the state."""
	context = runtime.context
	messages = ChatPromptTemplate.from_template(context.settings["prompts"]["research"]).invoke({"question": state["question"]})
	reply = context.llm.bind_tools(context.tools).invoke(messages)
	assert isinstance(reply, AIMessage)
	logger.info("Research for %r: the LLM chose %d tool calls", state["question"], len(reply.tool_calls))
	calls = []
	for index, call in enumerate(reply.tool_calls, start=1):
		logger.info("Tool call %d/%d: %s(%s)", index, len(reply.tool_calls), call["name"], call["args"])
		calls.append(call_tool(context.tools, call["name"], call["args"], call["id"], context.settings["templates"]))
	return {"research": [ResearchRecord(question=state["question"], calls=calls)]}
