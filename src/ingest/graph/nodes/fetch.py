import logging

from ingest.download import fetch as fetch_act
from ingest.graph.state import IngestState

logger = logging.getLogger(__name__)


def fetch(state: IngestState) -> dict:
	"""Find the act in data/sources/, or download it. A failed download stops the run."""
	chunking = state["settings"]["chunking"]
	logger.info("Stage 1/5: fetching %s (%s)", chunking["celex"], chunking["language"])
	return {"source": str(fetch_act(chunking["celex"], chunking["language"]))}
