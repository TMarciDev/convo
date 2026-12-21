"""The sources shown with an answer: the articles search_ai_act retrieved, merged across all searches."""


def merge_sources(research: list[dict]) -> list[dict]:
	"""One entry per article, with its best score and every chunk retrieved from it (once, in the act's order), best article first."""
	articles: dict[str, dict] = {}
	for record in research:
		for call in record["calls"]:
			for found in (call["artifact"] or {}).get("articles", []):
				article = articles.setdefault(found["article"], {**found, "chunks": {}})
				article["score"] = max(article["score"], found["score"])
				article["chunks"].update((chunk["id"], chunk) for chunk in found["chunks"])
	for article in articles.values():
		article["chunks"] = sorted(article["chunks"].values(), key=lambda chunk: int(chunk["id"].rsplit(":", 1)[1]))
	return sorted(articles.values(), key=lambda article: article["score"], reverse=True)
