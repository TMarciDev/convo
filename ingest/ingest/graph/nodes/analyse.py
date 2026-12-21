"""Ask the LLM, as structured output, for an article's questions and the tool entries it supports."""

import math

from langchain_core.prompts import ChatPromptTemplate
from langgraph.runtime import Runtime
from pydantic import BaseModel, Field, create_model

from ingest.graph.state import AnalyseState, Resources


def question_count(tokens: int, settings: dict) -> int:
	"""`per_block` questions per started block of `block_tokens`, between `min` and `max`; always even."""
	count = settings["per_block"] * math.ceil(tokens / settings["block_tokens"])
	count = max(settings["min"], min(settings["max"], count))
	return count - count % 2  # half formal, half everyday


def analysis_schema(kinds: dict[str, type[BaseModel]]) -> type[BaseModel]:
	"""The questions, and one list of entries per tool kind (empty if the article does not support it)."""
	fields: dict = {
		"formal": (list[str], Field(description="Questions in the regulation's own wording")),
		"everyday": (list[str], Field(description="Questions in everyday wording, as a layperson would ask")),
	}
	for name, kind in kinds.items():
		fields[name] = (list[kind], Field(default_factory=list, description=kind.__doc__ or name))
	return create_model("ArticleAnalysis", **fields)


def analyse(state: AnalyseState, runtime: Runtime[Resources]) -> dict:
	"""Write the article's questions, half formal and half everyday, as many as its size calls for."""
	settings = state["analysis"]
	article = state["article"]
	half = question_count(runtime.context.count_tokens(article.text), settings["questions"]) // 2
	chain = ChatPromptTemplate.from_template(settings["prompt"]) | runtime.context.llm.with_structured_output(
		analysis_schema(runtime.context.kinds)
	).with_retry(stop_after_attempt=settings["attempts"])  # the LLM sometimes loops until max_tokens
	result = chain.invoke({"act_title": state["act_title"], "article": article.text, "formal": half, "everyday": half})
	assert isinstance(result, BaseModel)
	questions = []
	for kind in ("formal", "everyday"):
		written = [question.strip() for question in getattr(result, kind) if question.strip()]
		if len(written) < half:
			print(f"Article {article.number}: the LLM wrote {len(written)} {kind} questions instead of {half}")
		questions += [{"kind": kind, "question": question} for question in written[:half]]
	records = [
		{"id": f"{state['celex']}:{article.number}:q{number}", "article": article.number, **question}
		for number, question in enumerate(questions, start=1)
	]
	entries = [
		{"kind": name, "article": article.number, "data": entry.model_dump()}
		for name in runtime.context.kinds
		for entry in getattr(result, name)
	]
	return {"questions": records, "tool_entries": entries}
