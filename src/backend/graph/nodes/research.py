import logging

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.prompts import ChatPromptTemplate
from langgraph.runtime import Runtime

from backend.graph.state import ResearchInput, Resources

logger = logging.getLogger(__name__)


def research(state: ResearchInput, runtime: Runtime[Resources]) -> dict:
	"""One round for one sub-question: the LLM chooses the tool calls, and each runs. The results go into the state."""
	context = runtime.context
	tools = {tool.name: tool for tool in context.tools}
	messages = ChatPromptTemplate.from_template(context.settings["prompts"]["research"]).invoke({"question": state["question"]})
	reply = context.llm.bind_tools(context.tools).invoke(messages)
	assert isinstance(reply, AIMessage)
	logger.info("Research for %r: the LLM chose %d tool calls", state["question"], len(reply.tool_calls))
	calls = []
	for index, call in enumerate(reply.tool_calls, start=1):
		logger.info("Tool call %d/%d: %s(%s)", index, len(reply.tool_calls), call["name"], call["args"])
		if call["name"] not in tools:
			logger.warning("The LLM called an unknown tool: %s", call["name"])
			calls.append({"tool": call["name"], "args": call["args"], "content": context.settings["templates"]["unknown_tool"].format(tool=call["name"]), "artifact": None})
			continue
		message = tools[call["name"]].invoke({**call, "type": "tool_call"})
		assert isinstance(message, ToolMessage)
		calls.append({"tool": call["name"], "args": call["args"], "content": message.content, "artifact": message.artifact})
	return {"research": [{"question": state["question"], "calls": calls}]}
