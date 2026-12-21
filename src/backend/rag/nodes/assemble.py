from langgraph.runtime import Runtime

from backend.rag.state import RagState, Resources


def without_contained(hits: list[dict]) -> list[dict]:
	"""Drop a hit whose text is already inside a higher-ranked one."""
	kept = []
	for hit in hits:
		if not any(hit["text"] in better["text"] for better in kept):
			kept.append(hit)
	return kept


def within_cap(hits: list[dict], count_tokens, cap: int) -> tuple[list[dict], int]:
	"""The hits that fit in the token cap, in rank order. A hit that does not fit is skipped, and a shorter one may still fit."""
	kept, tokens = [], 0
	for hit in hits:
		size = count_tokens(hit["text"])
		if tokens + size <= cap:
			kept.append(hit)
			tokens += size
	return kept, tokens


def by_article(hits: list[dict]) -> list[dict]:
	"""Group the hits by article, best article first. Within an article the chunks keep the act's order."""
	articles: dict[str, dict] = {}
	for hit in hits:
		group = articles.setdefault(hit["article"], {
			"article": hit["article"], "article_title": hit["article_title"], "score": hit["score"], "chunks": [],
		})
		group["chunks"].append(hit)
	for group in articles.values():
		group["chunks"].sort(key=lambda hit: int(hit["id"].rsplit(":", 1)[1]))
	return list(articles.values())  # hits come best first, so the first hit of an article is its best


def assemble(state: RagState, runtime: Runtime[Resources]) -> dict:
	"""Drop contained hits, cap the tokens, then group by article."""
	hits, tokens = within_cap(without_contained(state["hits"]), runtime.context.count_tokens, runtime.context.token_cap)
	return {"articles": by_article(hits), "tokens": tokens}
