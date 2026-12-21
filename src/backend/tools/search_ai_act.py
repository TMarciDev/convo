"""The search_ai_act tool: runs the RAG subgraph over the served run's chunks-<run>."""

import logging

from chromadb.api import ClientAPI
from langchain_core.tools import BaseTool, StructuredTool

from backend.config import ServingConfig, load_chunks
from backend.models import embeddings, token_counter
from backend.rag.state import Resources
from backend.rag.workflow import build_graph
from backend.tools.arguments import arguments

GRAPH = build_graph()
logger = logging.getLogger(__name__)


def resources(config: ServingConfig, client: ClientAPI) -> Resources:
	"""The RAG subgraph's resources for the served run, with its embedding model and tokenizer."""
	retrieval = config.settings["retrieval"]
	return Resources(
		client=client,
		collection=f"chunks-{config.run}",
		chunks=load_chunks(config.run),
		embeddings=embeddings(config.ingest["embedding"]),
		count_tokens=token_counter(config.ingest["embedding"]["tokenizer"]),
		top_k=retrieval["top_k"],
		token_cap=retrieval["token_cap"],
	)


def format_articles(articles: list[dict], templates: dict) -> str:
	"""The retrieved text for the LLM: per article, its heading (title, divisions, score), then each chunk with its refs."""
	if not articles:
		return templates["no_results"]
	parts = []
	for article in articles:
		lines = [templates["search_article"].format(
			article=article["article"], title=article["article_title"],
			divisions=" > ".join(article["chunks"][0]["path"]["divisions"]), score=article["score"],
		)]
		for chunk in article["chunks"]:
			lines += ["", templates["search_chunk"].format(id=chunk["id"], refs=", ".join(chunk["refs"]), text=chunk["text"])]
		parts.append("\n".join(lines))
	return "\n\n".join(parts)


def search_tool(context: Resources, settings: dict) -> BaseTool:
	"""The tool over one run, with the serving config's texts. The LLM gets the text; the articles and chunks travel as the artifact."""

	def search_ai_act(query: str) -> tuple[str, dict]:
		logger.info("search_ai_act: %r", query)
		result = GRAPH.invoke({"query": query}, context=context)
		return format_articles(result["articles"], settings["templates"]), result

	texts = settings["tools"]["search_ai_act"]
	return StructuredTool.from_function(
		search_ai_act,
		description=texts["description"],
		args_schema=arguments("SearchInputs", {"query": (str, ...)}, texts),
		response_format="content_and_artifact",
	)
