"""Read a run's toolbox.yaml and keep the entries a person has reviewed."""

from pathlib import Path

import yaml


def load_entries(path: str | Path) -> list[dict]:
	"""All entries, reviewed or not: {"kind", "article", "reviewed", "data"}."""
	path = Path(path)
	if not path.exists():
		return []
	return yaml.safe_load(path.read_text(encoding="utf-8")) or []


def reviewed_entries(path: str | Path) -> dict[str, list[dict]]:
	"""The reviewed entries, by kind. The backend builds one tool per kind from these."""
	by_kind: dict[str, list[dict]] = {}
	for entry in load_entries(path):
		if entry.get("reviewed") is True:
			by_kind.setdefault(entry["kind"], []).append(entry)
	return by_kind
