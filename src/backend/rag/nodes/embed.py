import logging

from langgraph.runtime import Runtime

from backend.rag.state import RagState, Resources

logger = logging.getLogger(__name__)


def embed(state: RagState, runtime: Runtime[Resources]) -> dict:
	"""Embed the query with the run's embedding model."""
	logger.info("RAG 1/3: embedding the query %r", state["query"])
	return {"vector": runtime.context.embeddings.embed_query(state["query"])}
