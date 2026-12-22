"""Read the active serving config and the run it serves: its ingest config and its chunks."""

import json
import logging
from dataclasses import dataclass
from functools import cache

import yaml

from backend.records import ChunkRecord
from shared import paths
from shared.serving import active_serving_config

logger = logging.getLogger(__name__)


@dataclass
class ServingConfig:
	name: str
	settings: dict  # the serving config
	run: str
	ingest: dict  # the run's archived ingest config: its embedding model and tokenizer


def load_config() -> ServingConfig:
	"""The active serving config, read again on every call, so a change takes effect on the next question."""
	name, settings = active_serving_config()
	run = settings["run"]
	logger.debug("Active serving config: %s (run %s)", name, run)
	ingest = yaml.safe_load((paths.RUNS_DIR / run / "ingest.yaml").read_text(encoding="utf-8"))
	return ServingConfig(name, settings, run, ingest)


@cache
def load_chunks(run: str) -> dict[str, ChunkRecord]:
	"""The run's chunk records by id. A run never changes, so it is read once."""
	chunks: dict[str, ChunkRecord] = {}
	with open(paths.RUNS_DIR / run / "chunks.jsonl", encoding="utf-8") as file:
		for line in file:
			record: ChunkRecord = json.loads(line)
			chunks[record["id"]] = record
	logger.info("Loaded %d chunks of the run %s", len(chunks), run)
	return chunks
