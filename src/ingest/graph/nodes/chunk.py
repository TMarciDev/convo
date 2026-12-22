from langgraph.runtime import Runtime

from ingest.graph.state import ArticleState, Resources
from ingest.store import chunk_records


def chunk(state: ArticleState, runtime: Runtime[Resources]) -> dict:
	"""Chunk one article with the structural splitter, which decides whether it needs splitting."""
	records = chunk_records(
		state["celex"], state["act_title"], [state["article"]], runtime.context.count_tokens, state["limit"]
	)
	runtime.context.chunked.advance(f"article {state['article'].number}: {len(records)} chunks")
	return {"chunks": records}
