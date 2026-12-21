import logging

from langgraph.runtime import Runtime

from ingest.graph.state import IngestState, Resources, ordered_chunks, ordered_questions
from ingest.store import embedded_text, write_collection

logger = logging.getLogger(__name__)


def embed(state: IngestState, runtime: Runtime[Resources]) -> dict:
	"""Embed the chunks into chunks-<run> and the questions into questions-<run>. A failed run leaves no collection behind."""
	settings = state["settings"]
	client, embeddings = runtime.context.client, runtime.context.embeddings
	metadata = {
		"embedding_model": settings["embedding"]["model"],
		"run": state["run"],
		"celex": settings["chunking"]["celex"],
	}
	chunks = ordered_chunks(state)
	questions = ordered_questions(state)
	logger.info("Stage 4/5: embedding %d chunks and %d questions with %s", len(chunks), len(questions), settings["embedding"]["model"])
	write_collection(client, f"chunks-{state['run']}", embeddings, {**metadata, "limit": settings["chunking"]["limit"]},
		ids=[record["id"] for record in chunks],
		texts=[embedded_text(record) for record in chunks],
		metadatas=[{
			"act": record["path"]["act"],
			"divisions": " > ".join(record["path"]["divisions"]),
			"article": record["article"],
			"refs": ", ".join(record["refs"]),
		} for record in chunks],
	)
	try:
		write_collection(client, f"questions-{state['run']}", embeddings, metadata,
			ids=[record["id"] for record in questions],
			texts=[record["question"] for record in questions],
			metadatas=[{"article": record["article"], "kind": record["kind"]} for record in questions],
		)
	except BaseException:
		client.delete_collection(f"chunks-{state['run']}")
		raise
	return {}
