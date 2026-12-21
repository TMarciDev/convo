from ingest.graph.state import IngestState, in_article_order, ordered_chunks, ordered_questions
from ingest.store import write_archive


def archive(state: IngestState) -> dict:
	"""Write the run archive, data/runs/<run>/."""
	folder = write_archive(
		state["run"], state["config_text"], state["settings"]["chunking"]["celex"], state["title"],
		ordered_chunks(state), ordered_questions(state), in_article_order(state, state.get("tool_entries", [])),
	)
	return {"archive": str(folder)}
