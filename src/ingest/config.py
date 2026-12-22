"""Read an ingest config: experiments/ingest/<run>.yaml, whose name is the run's name."""

import logging
from dataclasses import dataclass
from pathlib import Path

import yaml

INGEST_DIR = Path("experiments/ingest")  # relative to the repository root, or /app in the container
logger = logging.getLogger(__name__)


@dataclass
class IngestConfig:
	run: str
	text: str  # the file as written, archived with the run
	settings: dict


def load_config(run: str) -> IngestConfig:
	path = INGEST_DIR / f"{run}.yaml"
	if not path.exists():
		raise FileNotFoundError(f"no ingest config for the run {run}: {path}")
	logger.info("Reading the ingest config %s", path)
	text = path.read_text(encoding="utf-8")
	return IngestConfig(run, text, yaml.safe_load(text))
