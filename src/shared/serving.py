"""The active serving config: experiments/active.txt names one of experiments/serving/<name>.yaml."""

import yaml

from shared import paths


def active_serving_config() -> tuple[str, dict]:
	"""The active serving config's name and its settings, read from disk on every call."""
	name = (paths.EXPERIMENTS_DIR / "active.txt").read_text(encoding="utf-8").strip()
	path = paths.EXPERIMENTS_DIR / "serving" / f"{name}.yaml"
	if not path.exists():
		raise FileNotFoundError(f"no serving config named {name}: {path}")
	return name, yaml.safe_load(path.read_text(encoding="utf-8"))
