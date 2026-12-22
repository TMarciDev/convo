"""The load test: every question of the eval datasets sent to the backend's MCP `ask` at the same time, with each
answer, its graph output and its node timings saved for the report and for the LLM judge."""

import asyncio
import json
import logging
import time
from pathlib import Path

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.types import TextContent

logger = logging.getLogger(__name__)


def load_questions(folder: Path, datasets: list[str] | None = None) -> list[dict]:
	"""The rows of every qa-*.jsonl in the folder, or of the named datasets only (e.g. ["qa-e"]), in file order, each with
	its dataset's name."""
	paths = sorted(folder.glob("qa-*.jsonl"))
	if datasets:
		unknown = set(datasets) - {path.stem for path in paths}
		if unknown:
			raise FileNotFoundError(f"no dataset {', '.join(sorted(unknown))} in {folder}; there are {', '.join(p.stem for p in paths)}")
		paths = [path for path in paths if path.stem in datasets]
	rows = []
	for path in paths:
		with path.open(encoding="utf-8") as lines:
			rows += [{"dataset": path.stem, **json.loads(line)} for line in lines if line.strip()]
	return rows


def sample(rows: list[dict], size: int | None) -> list[dict]:
	"""`size` rows spread evenly over the list, so every dataset is in the sample; all rows if size is None."""
	if size is None or size >= len(rows):
		return rows
	return [rows[index * len(rows) // size] for index in range(size)]


async def ask(url: str, row: dict, progress: dict) -> dict:
	"""One question through MCP ask, with no client timeout: the questions queue in the backend.
	The record keeps the row (the question and its reference answer), the client's seconds and the graph's output."""
	began = time.perf_counter()
	output: dict = {}
	error = None
	try:
		async with httpx2.AsyncClient(timeout=None) as http, Client(streamable_http_client(url, http_client=http)) as client:
			result = await client.call_tool("ask", {"question": row["question"]})
		output = dict(result.structured_content or {})
		if result.is_error:
			error = result.content[0].text if isinstance(result.content[0], TextContent) else "error"
	except Exception as exception:  # a failed request is a result too
		error = f"{type(exception).__name__}: {exception}"
	seconds = round(time.perf_counter() - began, 3)
	progress["done"] += 1
	logger.info("%d/%d %s in %.1fs%s", progress["done"], progress["total"], row["id"], seconds, f": {error}" if error else "")
	reference = row.pop("answer", None)  # the dataset's answer; `output` holds the bot's
	return {**row, "reference": reference, "seconds": seconds, "error": error, "output": output}


async def run(url: str, rows: list[dict]) -> list[dict]:
	"""All questions at once."""
	progress = {"done": 0, "total": len(rows)}
	logger.info("Sending %d questions at once to %s", len(rows), url)
	return list(await asyncio.gather(*(ask(url, dict(row), progress) for row in rows)))
