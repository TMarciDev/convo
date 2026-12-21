"""Ask the LLM, as structured output, for an article's questions and the tool entries it supports.

After a failed validation it asks again, for the corrected tool entries only, with the error.
"""

import logging
import math

import yaml
from langchain_core.prompts import ChatPromptTemplate
from langgraph.runtime import Runtime
from pydantic import BaseModel, Field, create_model

from ingest.graph.state import AnalysisState, Resources
from shared.schema_texts import described
from shared.toolbox_schema.kinds.base import ToolKind

logger = logging.getLogger(__name__)


def question_count(tokens: int, settings: dict) -> int:
	"""`per_block` questions per started block of `block_tokens`, between `min` and `max`; always even."""
	count = settings["per_block"] * math.ceil(tokens / settings["block_tokens"])
	count = max(settings["min"], min(settings["max"], count))
	return count - count % 2  # half formal, half everyday


def analysis_schema(kinds: dict[str, type[ToolKind]], texts: dict, questions: bool = True) -> type[BaseModel]:
	"""The questions (unless only the entries are asked for), and one list of entries per tool kind (empty if the article
	does not support it), described by the ingest config's `analysis.schema`."""
	fields: dict = {}
	if questions:
		fields["formal"] = (list[str], ...)
		fields["everyday"] = (list[str], ...)
	for name, kind in kinds.items():
		fields[name] = (list[kind], Field(default_factory=list))
	return described(create_model("ArticleAnalysis" if questions else "ToolEntries", **fields), texts)


def ask(prompt: str, schema: type[BaseModel], values: dict, settings: dict, runtime: Runtime[Resources]) -> BaseModel:
	chain = ChatPromptTemplate.from_template(prompt) | runtime.context.llm.with_structured_output(
		schema
	).with_retry(stop_after_attempt=settings["attempts"])  # the LLM sometimes loops until max_tokens
	result = chain.invoke(values)
	assert isinstance(result, BaseModel)
	return result


def entries_of(result: BaseModel, article: str, runtime: Runtime[Resources]) -> list[dict]:
	return [
		{"kind": name, "article": article, "data": entry.model_dump()}
		for name in runtime.context.kinds
		for entry in getattr(result, name)
	]


def analyse(state: AnalysisState, runtime: Runtime[Resources]) -> dict:
	"""Write the article's questions, half formal and half everyday, as many as its size calls for, and its tool entries.

	With an error from validate, correct only the tool entries.
	"""
	if state.get("error"):
		return correct(state, runtime)
	settings = state["analysis"]
	article = state["article"]
	tokens = runtime.context.count_tokens(article.text)
	half = question_count(tokens, settings["questions"]) // 2
	logger.info("Article %s (%d tokens): asking the LLM for %d questions and the tool entries", article.number, tokens, 2 * half)
	result = ask(
		settings["prompt"], analysis_schema(runtime.context.kinds, settings["schema"]),
		{"act_title": state["act_title"], "article": article.text, "formal": half, "everyday": half}, settings, runtime,
	)
	questions = []
	for kind in ("formal", "everyday"):
		written = [question.strip() for question in getattr(result, kind) if question.strip()]
		if len(written) < half:
			logger.warning("Article %s: the LLM wrote %d %s questions instead of %d", article.number, len(written), kind, half)
		questions += [{"kind": kind, "question": question} for question in written[:half]]
	records = [
		{"id": f"{state['celex']}:{article.number}:q{number}", "article": article.number, **question}
		for number, question in enumerate(questions, start=1)
	]
	entries = entries_of(result, article.number, runtime)
	logger.info("Article %s: %d questions, %d tool entries", article.number, len(records), len(entries))
	return {"questions": records, "tool_entries": entries, "corrections": 0}


def correct(state: AnalysisState, runtime: Runtime[Resources]) -> dict:
	"""Ask again for the tool entries, with the ones that failed and the error; the questions stay."""
	settings = state["analysis"]
	article = state["article"]
	logger.info("Article %s: asking the LLM to correct the tool entries (correction %d)", article.number, state["corrections"] + 1)
	previous: dict[str, list] = {}
	for entry in state["tool_entries"]:
		previous.setdefault(entry["kind"], []).append(entry["data"])
	result = ask(
		settings["correction_prompt"], analysis_schema(runtime.context.kinds, settings["schema"], questions=False),
		{
			"act_title": state["act_title"], "article": article.text, "error": state["error"],
			"entries": yaml.safe_dump(previous, allow_unicode=True, sort_keys=False),
		},
		settings, runtime,
	)
	logger.info("Article %s: tool entries corrected after: %s", article.number, state['error'])
	return {"tool_entries": entries_of(result, article.number, runtime), "corrections": state["corrections"] + 1}
