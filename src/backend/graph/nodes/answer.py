import logging

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate
from langgraph.runtime import Runtime

from backend.graph.prompts import article_list, history_text
from backend.graph.state import GraphResources, GraphState
from backend.records import ResearchRecord

logger = logging.getLogger(__name__)


def format_research(research: list[ResearchRecord], templates: dict) -> str:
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


def answer(state: GraphState, runtime: Runtime[GraphResources]) -> dict:
	"""Write the answer from the stored results. After a failed check, rewrite the previous answer with the problem."""
	context = runtime.context
	prompts, templates = context.settings["prompts"], context.settings["templates"]
	messages = ChatPromptTemplate.from_template(prompts["answer"]).invoke(
		{
			"question": state["question"],
			"history": history_text(state, templates),
			"results": format_research(state.get("research", []), templates),
		}
	).to_messages()
	check = state.get("check")
	if check and check["retry"]:
		logger.info("Rewriting the answer (retry %d), unsupported articles: %s", check["retries"] + 1, check["unsupported"])
		messages += [
			AIMessage(state["answer"]),
			HumanMessage(prompts["answer_retry"].format(articles=article_list(check["unsupported"], templates))),
		]
	else:
		logger.info("Writing the answer from %d research records", len(state.get("research", [])))
	text = context.llm.invoke(messages).text
	logger.info("Answer written: %d characters", len(text))
	return {"answer": text}
