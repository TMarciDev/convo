"""Where the services find the configs and the runs: relative to the repository root, or /app in a container.

Read them as attributes (`paths.RUNS_DIR`), not with `from ... import`, so that tests can point them at a temporary folder.
"""

from pathlib import Path

EXPERIMENTS_DIR = Path("experiments")
RUNS_DIR = Path("data/runs")
