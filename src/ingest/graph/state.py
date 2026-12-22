"""The ingest graph's state, and the resources its nodes use (passed as the graph's runtime context)."""

import operator
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Annotated, TypedDict

from chromadb.api import ClientAPI
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel

from ingest.chunking import ActTitle, Article
from shared.log import Progress
from shared.toolbox_schema.kinds.base import ToolKind


@dataclass
class Resources:
	"""Built by main.py from the ingest config; tests pass fakes."""

	client: ClientAPI  # Chroma
	embeddings: Embeddings
	count_tokens: Callable[[str], int]  # with the embedding model's tokenizer
	llm: BaseChatModel  # for the article analysis
	kinds: dict[str, type[ToolKind]] = field(default_factory=dict)  # the tool kinds, by name, that analyse looks for
	# the articles analysed and chunked so far, logged with the percentage done; parse starts them
	analysed: Progress = field(default_factory=lambda: Progress("ingest.analysis", "Article analysis"))
	chunked: Progress = field(default_factory=lambda: Progress("ingest.chunking", "Chunking"))


class IngestInput(TypedDict):
	run: str
	settings: dict  # the ingest config
	config_text: str  # the ingest config as written, for the archive


class IngestState(IngestInput):
	"""Each node reads only what the nodes before it have written, and returns a dict of updates."""

	source: str  # the act's HTML file
	title: ActTitle
	articles: list[Article]  # only the configured ones, if the config lists any
	chunks: Annotated[list[dict], operator.add]  # one record per chunk, added by each article's chunk node
	questions: Annotated[list[dict], operator.add]  # one record per question, added by each article's analysis
	tool_entries: Annotated[list[dict], operator.add]  # kind, article and data, added by each article's analysis
	archive: str  # the run archive's folder


def in_article_order(state: IngestState, records: list[dict]) -> list[dict]:
	"""Records in the act's article order, whatever order the parallel nodes finished in."""
	position = {article.number: index for index, article in enumerate(state["articles"])}
	return sorted(records, key=lambda record: position[record["article"]])


def ordered_chunks(state: IngestState) -> list[dict]:
	return in_article_order(state, state["chunks"])


def ordered_questions(state: IngestState) -> list[dict]:
	return in_article_order(state, state.get("questions", []))


class ArticleState(TypedDict):
	"""What one article's chunk node gets."""

	celex: str
	act_title: str
	limit: int
	article: Article


class AnalysisInput(TypedDict):
	"""What one article's analysis gets."""

	celex: str
	act_title: str
	analysis: dict  # the ingest config's analysis section
	article: Article


class AnalysisState(AnalysisInput):
	"""One article's analysis subgraph: analyse, then validate, and back to analyse with the error on a mismatch."""

	questions: list[dict]
	tool_entries: list[dict]  # replaced, not added to, by a correction
	error: str  # the last validation's mismatches; empty if the entries match the text
	corrections: int  # how many times analyse has corrected the entries


class AnalysisOutput(TypedDict):
	"""What the analysis subgraph adds to the run's state."""

	questions: list[dict]
	tool_entries: list[dict]
