"""One question's run of the main graph, as the messages the client gets."""

import os
from collections.abc import Iterator
from functools import cache
from typing import cast

import chromadb
from chromadb.api import ClientAPI

from backend.config import ServingConfig, load_config
from backend.graph.state import Resources
from backend.graph.workflow import build_graph, resources as graph_resources
from backend.sources import merge_sources

GRAPH = build_graph()


@cache
def chroma() -> ClientAPI:
	return chromadb.HttpClient(host=os.environ["CHROMA_HOST"], port=int(os.environ["CHROMA_PORT"]))


def resources(config: ServingConfig) -> Resources:
	"""The tools and the LLM the serving config names. Tests replace this with fakes."""
	return graph_resources(config, chroma())


def events(question: str) -> Iterator[dict]:
	"""Runs the graph with the serving config as it is now, and yields, in this order:
	- `node`: each finished node with its output;
	- `sources`: once research is done, the retrieved articles;
	- `token`: the answer's markdown as the LLM writes it;
	- `retry`: the citation check rejected the draft, so the client clears it and a new one streams;
	- `answer`: the whole output, with the final markdown (and the warning, if the check still failed);
	- or `error` instead of `answer`, if the run fails.
	Blocking: the API runs it in the thread pool."""
	try:
		context = resources(load_config())  # the config is read again for every question
		result: dict = {}
		for mode, chunk in GRAPH.stream({"question": question}, context=context, stream_mode=["updates", "messages", "values"]):
			if mode == "messages":  # (message chunk, metadata) from every LLM call; only the answer's are sent
				message, metadata = cast(tuple, chunk)
				if metadata["langgraph_node"] == "answer" and message.text:
					yield {"type": "token", "text": message.text}
			elif mode == "updates":  # {node: its output}
				for node, output in cast(dict, chunk).items():
					yield {"type": "node", "node": node, "output": output}
					if node == "check" and output["check"]["retry"]:
						yield {"type": "retry"}
			else:  # the whole output so far; the last one is the answer
				values = cast(dict, chunk)
				if values.get("research") and not result.get("research"):  # research has just finished
					yield {"type": "sources", "sources": merge_sources(values["research"])}
				result = values
		yield {"type": "answer", **result}
	except Exception as error:
		yield {"type": "error", "error": f"{type(error).__name__}: {error}"}
