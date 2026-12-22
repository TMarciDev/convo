import logging

from langgraph.runtime import Runtime

from backend.rag.state import RagResources, RagState
from backend.records import Hit

logger = logging.getLogger(__name__)


def search(state: RagState, runtime: Runtime[RagResources]) -> dict:
	"""The top-k chunks of chunks-<run>, best first, as the run's records with a score (cosine similarity)."""
	context = runtime.context
	logger.info("RAG 2/3: searching the top %d in %s", context.top_k, context.collection)
	result = context.client.get_collection(context.collection).query(
		query_embeddings=[state["vector"]], n_results=context.top_k, include=["distances"]
	)
	distances = result["distances"] or [[]]
	hits = [
		Hit(**context.chunks[id], score=1 - distance)  # the collection uses cosine distance
		for id, distance in zip(result["ids"][0], distances[0])
	]
	logger.info("Found %d hits, best score %.3f", len(hits), hits[0]["score"] if hits else 0.0)
	return {"hits": hits}
