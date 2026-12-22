import logging
from collections.abc import Callable

from langgraph.runtime import Runtime

from backend.rag.state import RagResources, RagState
from backend.records import FoundArticle, Hit, chunk_position

logger = logging.getLogger(__name__)


def without_contained(hits: list[Hit]) -> list[Hit]:
	"""Drop a hit whose text is already inside a higher-ranked one."""
	kept: list[Hit] = []
	for hit in hits:
		if not any(hit["text"] in better["text"] for better in kept):
			kept.append(hit)
	return kept


def within_cap(hits: list[Hit], count_tokens: Callable[[str], int], cap: int) -> tuple[list[Hit], int]:
	"""The hits that fit in the token cap, in rank order. A hit that does not fit is skipped, and a shorter one may still fit."""
	kept: list[Hit] = []
	tokens = 0
	for hit in hits:
		size = count_tokens(hit["text"])
		if tokens + size <= cap:
			kept.append(hit)
			tokens += size
	return kept, tokens


def by_article(hits: list[Hit]) -> list[FoundArticle]:
	"""Group the hits by article, best article first. Within an article the chunks keep the act's order."""
	articles: dict[str, FoundArticle] = {}
	for hit in hits:  # best first, so the first hit of an article is its best
		group = articles.setdefault(hit["article"], FoundArticle(
			article=hit["article"], article_title=hit["article_title"], score=hit["score"], chunks=[],
		))
		group["chunks"].append(hit)
	for group in articles.values():
		group["chunks"].sort(key=chunk_position)
	return list(articles.values())


def assemble(state: RagState, runtime: Runtime[RagResources]) -> dict:
	"""Drop contained hits, cap the tokens, then group by article."""
	distinct = without_contained(state["hits"])
	hits, tokens = within_cap(distinct, runtime.context.count_tokens, runtime.context.token_cap)
	articles = by_article(hits)
	logger.info("RAG 3/3: kept %d of %d hits (%d contained in others, %d over the cap), %d tokens, articles %s",
		len(hits), len(state["hits"]), len(state["hits"]) - len(distinct), len(distinct) - len(hits), tokens,
		", ".join(article["article"] for article in articles))
	return {"articles": articles, "tokens": tokens}
