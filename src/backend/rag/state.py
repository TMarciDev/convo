"""The RAG subgraph's state, and the resources its nodes use (passed as the graph's runtime context)."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TypedDict

from chromadb.api import ClientAPI
from langchain_core.embeddings import Embeddings


@dataclass
class Resources:
	"""Built by search_ai_act from the serving config and its run; tests pass fakes."""

	client: ClientAPI  # Chroma
	collection: str  # chunks-<run>
	chunks: dict[str, dict]  # the run's chunk records by id, from its archive
	embeddings: Embeddings  # the run's embedding model
	count_tokens: Callable[[str], int]  # with the run's tokenizer
	top_k: int
	token_cap: int


class RagInput(TypedDict):
	query: str


class RagOutput(TypedDict):
	articles: list[dict]  # article, article_title, score (the best of its chunks), chunks
	tokens: int  # in the chunk texts kept


class RagState(RagInput, RagOutput):
	"""Each node reads only what the nodes before it have written, and returns a dict of updates."""

	vector: list[float]
	hits: list[dict]  # the chunk records, best first, each with its score
