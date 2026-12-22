"""The records the graph, its tools and the API pass around: chunks, search results, tool calls and the citation check."""

from collections.abc import Iterator
from typing import Any, TypedDict


class ChunkPath(TypedDict):
	act: str  # the CELEX number
	act_title: str  # the short title
	divisions: list[str]  # e.g. ["II. FEJEZET – TILTOTT MI-GYAKORLATOK"]


class ChunkRecord(TypedDict):
	"""One line of a run's chunks.jsonl."""

	id: str  # <celex>:<article>:<n>, n counting the article's chunks in the act's order
	path: ChunkPath
	article: str
	article_title: str
	refs: list[str]  # the units inside, e.g. ["(1) a)"]; empty for a whole article
	text: str


class Hit(ChunkRecord):
	"""A chunk found by search_ai_act."""

	score: float  # cosine similarity to the query


class FoundArticle(TypedDict):
	"""The hits of one article, in the act's order."""

	article: str
	article_title: str
	score: float  # the best of its chunks
	chunks: list[Hit]


class ToolCall(TypedDict):
	tool: str
	args: dict[str, Any]
	content: Any  # what the LLM gets: the tool message's content
	artifact: dict | None  # search_ai_act's RAG output or the fine calculation; None if the call failed


class ResearchRecord(TypedDict):
	"""One research node's result: its sub-question and the tool calls the LLM chose for it."""

	question: str
	calls: list[ToolCall]


class CitationCheck(TypedDict):
	cited: list[str]  # the article numbers in the answer, in order of first mention
	unsupported: list[str]  # the cited ones no tool result holds
	retries: int  # how many times the answer has been rewritten
	retry: bool  # whether the answer is rewritten once more


def chunk_position(chunk: ChunkRecord) -> int:
	"""The chunk's place in its article, from its id, to sort chunks in the act's order."""
	return int(chunk["id"].rsplit(":", 1)[1])


def found_articles(research: list[ResearchRecord]) -> Iterator[FoundArticle]:
	"""The articles of every search_ai_act call; other tools have no `articles` in their artifact."""
	for record in research:
		for call in record["calls"]:
			yield from (call["artifact"] or {}).get("articles", [])
