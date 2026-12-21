"""One question's run of the main graph, as the messages the client gets."""

import logging
import os
import time
from collections.abc import Iterator
from functools import cache
from typing import cast

import chromadb
from chromadb.api import ClientAPI

from backend.config import ServingConfig, load_config
from backend.graph.state import GraphInput, Resources
from backend.graph.workflow import build_graph, resources as graph_resources
from backend.history import Message, recent
from backend.sources import merge_sources
from shared.log import Progress

GRAPH = build_graph()
logger = logging.getLogger(__name__)


@cache
def chroma() -> ClientAPI:
	logger.info("Connecting to Chroma at %s:%s", os.environ["CHROMA_HOST"], os.environ["CHROMA_PORT"])
	return chromadb.HttpClient(host=os.environ["CHROMA_HOST"], port=int(os.environ["CHROMA_PORT"]))


def resources(config: ServingConfig) -> Resources:
	"""The tools and the LLM the serving config names. Tests replace this with fakes."""
	return graph_resources(config, chroma())


def events(question: str, history: list[Message] | None = None, session: str | None = None) -> Iterator[dict]:
	"""Runs the graph with the serving config as it is now, given the newest messages of `history` that fit its limits,
	and yields, in this order:
	- `node`: each finished node with its output;
	- `sources`: once research is done, the retrieved articles;
	- `token`: the answer's markdown as the LLM writes it;
	- `retry`: the citation check rejected the draft, so the client clears it and a new one streams;
	- `answer`: the whole output, with the final markdown (and the warning, if the check still failed);
	- or `error` instead of `answer`, if the run fails.
	`session` groups the run's traces in Phoenix (the instrumentor reads `session_id` from the run's metadata).
	Blocking: the API runs it in the thread pool."""
	began = time.perf_counter()
	try:
		config = load_config()  # read again for every question
		context = resources(config)
		graph_input = GraphInput(question=question, history=recent(history or [], config.settings["history"]))
		logger.info("Run started with the serving config %s (run %s), %d history messages, tools: %s",
			config.name, config.run, len(graph_input.get("history", [])), ", ".join(tool.name for tool in context.tools))
		result: dict = {}
		metadata = {"session_id": session} if session else {}
		research = Progress(__name__, "Research")
		step = 0
		for mode, chunk in GRAPH.stream(
			graph_input, {"metadata": metadata}, context=context, stream_mode=["updates", "messages", "values"]
		):
			if mode == "messages":  # (message chunk, metadata) from every LLM call; only the reply's are sent
				message, metadata = cast(tuple, chunk)
				if metadata["langgraph_node"] in ("answer", "refuse") and message.text:
					yield {"type": "token", "text": message.text}
			elif mode == "updates":  # {node: its output}
				for node, output in cast(dict, chunk).items():
					step += 1
					logger.info("Step %d: %s done [%.1fs]", step, node, time.perf_counter() - began)
					if node in ("analyse", "decompose") and (output or {}).get("sub_questions"):
						research.start(len(output["sub_questions"]))
					elif node == "research":
						research.advance(output["research"][0]["question"])
					yield {"type": "node", "node": node, "output": output}
					if node == "check" and output["check"]["retry"]:
						yield {"type": "retry"}
			else:  # the whole output so far; the last one is the answer
				values = cast(dict, chunk)
				if values.get("research") and not result.get("research"):  # research has just finished
					yield {"type": "sources", "sources": merge_sources(values["research"])}
				result = values
		logger.info("Run finished in %.1fs after %d steps: route %s, answer of %d characters", time.perf_counter() - began, step,
			result.get("route"), len(result.get("answer", "")))
		yield {"type": "answer", **result}
	except Exception as error:
		logger.exception("The run failed after %.1fs: %s", time.perf_counter() - began, question)
		yield {"type": "error", "error": f"{type(error).__name__}: {error}"}
