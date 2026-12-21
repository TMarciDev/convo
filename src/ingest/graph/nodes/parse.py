import logging

from langgraph.runtime import Runtime

from ingest.chunking import load_articles, load_title
from ingest.graph.state import IngestState, Resources

logger = logging.getLogger(__name__)


def parse(state: IngestState, runtime: Runtime[Resources]) -> dict:
	"""Split the act into articles, with their titles and divisions, and keep only the configured ones, if any."""
	logger.info("Stage 2/5: parsing %s", state["source"])
	articles = load_articles(state["source"])
	logger.info("Found %d articles in the act", len(articles))
	if not articles:
		raise ValueError(f"no articles found in {state['source']}")
	keep = state["settings"]["chunking"].get("articles")
	if keep is not None:
		keep = [str(number) for number in keep]
		missing = set(keep) - {article.number for article in articles}
		if missing:
			raise ValueError(f"the act has no article {', '.join(sorted(missing))}")
		articles = [article for article in articles if article.number in keep]
		logger.info("Keeping the %d configured articles: %s", len(articles), ", ".join(keep))
	logger.info("Stage 3/5: chunking and analysing %d articles in parallel", len(articles))
	runtime.context.chunked.start(len(articles))
	runtime.context.analysed.start(len(articles))
	return {"title": load_title(state["source"]), "articles": articles}
