"""The sources shown with an answer: the articles search_ai_act retrieved, merged across all searches."""

from backend.records import FoundArticle, Hit, ResearchRecord, chunk_position, found_articles


def merge_sources(research: list[ResearchRecord]) -> list[FoundArticle]:
	"""One entry per article, with its best score and every chunk retrieved from it (once, in the act's order), best article first."""
	best: dict[str, FoundArticle] = {}
	chunks: dict[str, dict[str, Hit]] = {}  # by article, then by chunk id
	for found in found_articles(research):
		number = found["article"]
		if number not in best or found["score"] > best[number]["score"]:
			best[number] = found
		chunks.setdefault(number, {}).update((chunk["id"], chunk) for chunk in found["chunks"])
	merged = [
		FoundArticle(article=number, article_title=article["article_title"], score=article["score"],
			chunks=sorted(chunks[number].values(), key=chunk_position))
		for number, article in best.items()
	]
	return sorted(merged, key=lambda article: article["score"], reverse=True)
