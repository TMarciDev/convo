from langgraph.runtime import Runtime

from backend.rag.state import RagState, Resources


def embed(state: RagState, runtime: Runtime[Resources]) -> dict:
	"""Embed the query with the run's embedding model."""
	return {"vector": runtime.context.embeddings.embed_query(state["query"])}
