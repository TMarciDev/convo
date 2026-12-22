"""The eval commands. Needs the backend up (`docker compose up -d`).

Load test, all questions of data/eval/qa-*.jsonl at once through MCP ask, or an even sample of them, or the questions
of the named datasets only (e.g. the new questions of the functional evaluation):
	docker compose run --rm eval load [--sample N] [--dataset qa-e ...]
It writes data/eval/results/<time>-<serving config>-<model>[-<datasets>]/: answers.jsonl (each question, its reference
answer, the seconds, the error and the graph's whole output with its node timings), run.json and latency.md.
"""

import argparse
import asyncio
import json
import logging
import os
import re
import time
from datetime import datetime
from pathlib import Path

from eval.load import load_questions, run, sample
from eval.report import markdown
from shared.log import setup_logging
from shared.serving import active_serving_config

DATA = Path("data/eval")
logger = logging.getLogger(__name__)


def load(size: int | None, datasets: list[str] | None) -> None:
	rows = sample(load_questions(DATA, datasets), size)
	serving, settings = active_serving_config()  # as the backend reads it, for the record of the run
	model = settings["llm"]["model"]
	safe_model = re.sub(r"[^\w.-]", "-", model)  # gemma4:31b -> gemma4-31b, a valid folder name on Windows
	name = "-".join([f"{datetime.now():%Y%m%d-%H%M%S}", serving, safe_model, *(datasets or [])])
	began = time.perf_counter()
	records = asyncio.run(run(os.environ["MCP_URL"], rows))
	meta = {"name": name, "serving": serving, "run": settings["run"], "model": model, "base_url": settings["llm"]["base_url"],
		"questions": len(rows), "sample": size, "datasets": datasets, "wall_seconds": round(time.perf_counter() - began, 3)}
	folder = DATA / "results" / name
	folder.mkdir(parents=True)
	with (folder / "answers.jsonl").open("w", encoding="utf-8") as answers:
		answers.writelines(json.dumps(record, ensure_ascii=False) + "\n" for record in records)
	(folder / "run.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
	(folder / "latency.md").write_text(markdown(meta, records), encoding="utf-8")
	logger.info("Wrote %s: %d answers, %d errors, %.1fs", folder, len(records), sum(1 for r in records if r["error"]), meta["wall_seconds"])


def main() -> None:
	setup_logging()
	parser = argparse.ArgumentParser(prog="eval")
	commands = parser.add_subparsers(dest="command", required=True)
	load_command = commands.add_parser("load", help="the load test through MCP ask")
	load_command.add_argument("--sample", type=int, help="this many questions, spread evenly over the datasets")
	load_command.add_argument("--dataset", action="append", help="only this dataset, e.g. qa-e; may be given more than once")
	args = parser.parse_args()
	if args.command == "load":
		load(args.sample, args.dataset)


if __name__ == "__main__":
	main()
