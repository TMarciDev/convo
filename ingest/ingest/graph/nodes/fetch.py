from ingest.download import fetch as fetch_act
from ingest.graph.state import IngestState


def fetch(state: IngestState) -> dict:
	"""Find the act in data/sources/, or download it. A failed download stops the run."""
	chunking = state["settings"]["chunking"]
	return {"source": str(fetch_act(chunking["celex"], chunking["language"]))}
