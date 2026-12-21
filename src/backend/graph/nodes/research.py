from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.prompts import ChatPromptTemplate
from langgraph.runtime import Runtime

from backend.graph.state import ResearchInput, Resources


def research(state: ResearchInput, runtime: Runtime[Resources]) -> dict:
	"""One round for one sub-question: the LLM chooses the tool calls, and each runs. The results go into the state."""
	context = runtime.context
	tools = {tool.name: tool for tool in context.tools}
	messages = ChatPromptTemplate.from_template(context.settings["prompts"]["research"]).invoke({"question": state["question"]})
	reply = context.llm.bind_tools(context.tools).invoke(messages)
	assert isinstance(reply, AIMessage)
	calls = []
	for call in reply.tool_calls:
		if call["name"] not in tools:
			calls.append({"tool": call["name"], "args": call["args"], "content": context.settings["templates"]["unknown_tool"].format(tool=call["name"]), "artifact": None})
			continue
		message = tools[call["name"]].invoke({**call, "type": "tool_call"})
		assert isinstance(message, ToolMessage)
		calls.append({"tool": call["name"], "args": call["args"], "content": message.content, "artifact": message.artifact})
	return {"research": [{"question": state["question"], "calls": calls}]}
