from ingest.chunking import load_articles, load_title
from ingest.graph.state import IngestState


def parse(state: IngestState) -> dict:
	"""Split the act into articles, with their titles and divisions, and keep only the configured ones, if any."""
	articles = load_articles(state["source"])
	if not articles:
		raise ValueError(f"no articles found in {state['source']}")
	keep = state["settings"]["chunking"].get("articles")
	if keep is not None:
		keep = [str(number) for number in keep]
		missing = set(keep) - {article.number for article in articles}
		if missing:
			raise ValueError(f"the act has no article {', '.join(sorted(missing))}")
		articles = [article for article in articles if article.number in keep]
	return {"title": load_title(state["source"]), "articles": articles}
