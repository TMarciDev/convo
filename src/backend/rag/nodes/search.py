from langgraph.runtime import Runtime

from backend.rag.state import RagState, Resources


def search(state: RagState, runtime: Runtime[Resources]) -> dict:
	"""The top-k chunks of chunks-<run>, best first, as the run's records with a score (cosine similarity)."""
	context = runtime.context
	result = context.client.get_collection(context.collection).query(
		query_embeddings=[state["vector"]], n_results=context.top_k, include=["distances"]
	)
	distances = result["distances"] or [[]]
	hits = [
		{**context.chunks[id], "score": 1 - distance}  # the collection uses cosine distance
		for id, distance in zip(result["ids"][0], distances[0])
	]
	return {"hits": hits}
