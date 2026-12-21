"""Read the active serving config and the run it serves: its ingest config and its chunks."""

import json
import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import yaml

EXPERIMENTS_DIR = Path("experiments")  # relative to the repository root, or /app in the container
RUNS_DIR = Path("data/runs")
logger = logging.getLogger(__name__)


@dataclass
class ServingConfig:
	name: str
	settings: dict  # the serving config
	run: str
	ingest: dict  # the run's archived ingest config: its embedding model and tokenizer


def load_config() -> ServingConfig:
	"""The active serving config, read again on every call, so a change takes effect on the next question."""
	name = (EXPERIMENTS_DIR / "active.txt").read_text(encoding="utf-8").strip()
	path = EXPERIMENTS_DIR / "serving" / f"{name}.yaml"
	if not path.exists():
		raise FileNotFoundError(f"no serving config named {name}: {path}")
	settings = yaml.safe_load(path.read_text(encoding="utf-8"))
	run = settings["run"]
	logger.debug("Active serving config: %s (run %s)", name, run)
	ingest = yaml.safe_load((RUNS_DIR / run / "ingest.yaml").read_text(encoding="utf-8"))
	return ServingConfig(name, settings, run, ingest)


@cache
def load_chunks(run: str) -> dict[str, dict]:
	"""The run's chunk records by id. A run never changes, so it is read once."""
	chunks = {}
	with open(RUNS_DIR / run / "chunks.jsonl", encoding="utf-8") as file:
		for line in file:
			record = json.loads(line)
			chunks[record["id"]] = record
	logger.info("Loaded %d chunks of the run %s", len(chunks), run)
	return chunks
