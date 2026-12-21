from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate
from langgraph.runtime import Runtime

from backend.graph.state import GraphState, Resources


def format_research(research: list[dict], templates: dict) -> str:
	"""The tool results for the LLM, per sub-question and tool call."""
	parts = []
	for record in research:
		lines = [templates["research_question"].format(question=record["question"])]
		if not record["calls"]:
			lines.append(templates["no_tool_calls"])
		for call in record["calls"]:
			lines += ["", f"### {call['tool']}({call['args']})", str(call["content"])]
		parts.append("\n".join(lines))
	return "\n\n".join(parts)


def answer(state: GraphState, runtime: Runtime[Resources]) -> dict:
	"""Write the answer from the stored results. After a failed check, rewrite the previous answer with the problem."""
	context = runtime.context
	prompts, templates = context.settings["prompts"], context.settings["templates"]
	messages = ChatPromptTemplate.from_template(prompts["answer"]).invoke(
		{"question": state["question"], "results": format_research(state.get("research", []), templates)}
	).to_messages()
	check = state.get("check")
	if check and check["retry"]:
		messages += [
			AIMessage(state["answer"]),
			HumanMessage(prompts["answer_retry"].format(
				articles=", ".join(templates["article"].format(article=a) for a in check["unsupported"])
			)),
		]
	return {"answer": context.llm.invoke(messages).text}
