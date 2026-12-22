"""The latency report of a load test, in markdown: per question and per node."""

import math
from collections import Counter


def percentile(values: list[float], p: float) -> float:
	"""The nearest-rank percentile."""
	ordered = sorted(values)
	return ordered[max(0, math.ceil(p / 100 * len(ordered)) - 1)]


def stats(values: list[float]) -> list[str]:
	"""Mean, p50, p95 and max, in seconds."""
	if not values:
		return ["–"] * 4
	return [f"{sum(values) / len(values):.1f}", f"{percentile(values, 50):.1f}", f"{percentile(values, 95):.1f}", f"{max(values):.1f}"]


def phases(record: dict) -> dict[str, float] | None:
	"""A question's seconds split in three: `wait` before the backend started its run (the queue for a worker thread and the
	HTTP), `setup` from then to the first node (the serving config, the tools and the models), and `graph` from the first
	node's start to the last node's end. None if no node finished."""
	timings = [timing for timing in record["output"].get("timings", []) if timing["seconds"] is not None]
	if not timings:
		return None
	first = min(timing["start"] for timing in timings)
	last = max(timing["start"] + timing["seconds"] for timing in timings)
	return {"wait": record["seconds"] - last, "setup": first, "graph": last - first}


def table(header: list[str], rows: list[list[str]]) -> list[str]:
	return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + ["| " + " | ".join(row) + " |" for row in rows]


def markdown(meta: dict, records: list[dict]) -> str:
	"""The run, the time per question and the time per node, the slowest node first by its total time."""
	errors = [record for record in records if record["error"]]
	routes = Counter(record["output"].get("route", "–") for record in records if not record["error"])
	split = [p for p in (phases(record) for record in records) if p]
	lines = [
		f"# Load test {meta['name']}",
		"",
		f"- Serving config `{meta['serving']}`, run `{meta['run']}`, LLM `{meta['model']}` at {meta['base_url']}",
		f"- {len(records)} questions sent at once; {len(errors)} errors",
		f"- Wall time {meta['wall_seconds']:.1f}s, {60 * len(records) / meta['wall_seconds']:.1f} questions per minute",
		f"- Routes: {', '.join(f'{route} {count}' for route, count in routes.most_common())}",
		"",
		"## Per question (seconds)",
		"",
		*table(["", "mean", "p50", "p95", "max"], [
			["total, as the client saw it", *stats([record["seconds"] for record in records])],
			["wait before the run", *stats([p["wait"] for p in split])],
			["setup before the first node", *stats([p["setup"] for p in split])],
			["graph", *stats([p["graph"] for p in split])],
		]),
		"",
		"## Per node (seconds)",
		"",
		"A node inside another one (the RAG subgraph inside research) is named after it. Research runs once per sub-question, "
		"in parallel, and answer and check again after a failed citation check. LLM and tool are the node's own LLM and tool "
		"calls, as a mean per run.",
		"",
	]
	runs: dict[str, list[dict]] = {}
	for record in records:
		for timing in record["output"].get("timings", []):
			if timing["seconds"] is not None:
				runs.setdefault(f"{timing['parent']} > {timing['node']}" if timing["parent"] else timing["node"], []).append(timing)
	rows = []
	for node, timings in sorted(runs.items(), key=lambda item: -sum(timing["seconds"] for timing in item[1])):
		seconds = [timing["seconds"] for timing in timings]
		rows.append([node, str(len(timings)), f"{sum(seconds):.0f}", *stats(seconds),
			f"{sum(timing['llm_seconds'] for timing in timings) / len(timings):.1f}",
			f"{sum(timing['tool_seconds'] for timing in timings) / len(timings):.1f}"])
	lines += table(["node", "runs", "total", "mean", "p50", "p95", "max", "LLM", "tool"], rows)
	if errors:
		lines += ["", "## Errors", ""] + [f"- `{record['id']}`: {record['error']}" for record in errors]
	return "\n".join(lines) + "\n"
