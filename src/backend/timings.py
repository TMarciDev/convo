"""How long each node of one graph run took, and how much of that its LLM calls and its tool calls took."""

import threading
import time
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler


class NodeTimer(BaseCallbackHandler):
	"""A callback handler for one graph run. Each node run is a record, also each parallel research node and each node of
	the RAG subgraph that search_ai_act runs:
	- `node`: its name;
	- `parent`: the node it ran inside (research for the RAG subgraph's nodes), or None for a main graph node;
	- `start`: when it started, in seconds since the timer was made;
	- `seconds`: how long it took (None if it has not finished);
	- `llm_seconds`, `tool_seconds`: the time its own LLM calls and tool calls took (a node of a subgraph a tool runs is
	  counted in the tool's time, and also has a record of its own);
	- `error`: whether it ended with an error.
	The graph runs nodes in worker threads, so the callbacks hold a lock."""

	def __init__(self):
		self.began = time.perf_counter()
		self._lock = threading.Lock()
		self._parents: dict[UUID, UUID | None] = {}  # every run's parent run
		self._starts: dict[UUID, float] = {}
		self._nodes: dict[UUID, dict] = {}  # the records, by the node's run id

	def records(self) -> list[dict]:
		"""The node records in the order they started."""
		with self._lock:
			return sorted((dict(record) for record in self._nodes.values()), key=lambda record: record["start"])

	def _enclosing_node(self, run_id: UUID) -> UUID | None:
		"""The nearest node run above this run."""
		parent = self._parents.get(run_id)
		while parent is not None and parent not in self._nodes:
			parent = self._parents.get(parent)
		return parent

	def _start(self, run_id: UUID, parent_run_id: UUID | None) -> float:
		now = time.perf_counter()
		with self._lock:
			self._parents[run_id] = parent_run_id
			self._starts[run_id] = now
		return now

	def _end(self, run_id: UUID, field: str) -> None:
		"""Adds the run's time to its enclosing node's `field`."""
		with self._lock:
			seconds = time.perf_counter() - self._starts.pop(run_id, time.perf_counter())
			node = self._enclosing_node(run_id)
			if node is not None:
				self._nodes[node][field] = round(self._nodes[node][field] + seconds, 3)

	def on_chain_start(self, serialized: Any, inputs: Any, *, run_id: UUID, parent_run_id: UUID | None = None,
			metadata: dict[str, Any] | None = None, **kwargs: Any) -> None:
		now = self._start(run_id, parent_run_id)
		name = kwargs.get("name")
		if not name or name != (metadata or {}).get("langgraph_node"):  # not a node: the graph itself or a chain in a node
			return
		with self._lock:
			parent = self._enclosing_node(run_id)
			if parent is not None and self._nodes[parent]["node"] == name:  # a run the node makes under its own name
				return
			self._nodes[run_id] = {"node": name, "parent": self._nodes[parent]["node"] if parent else None,
				"start": round(now - self.began, 3), "seconds": None, "llm_seconds": 0.0, "tool_seconds": 0.0, "error": False}

	def on_chain_end(self, outputs: Any, *, run_id: UUID, **kwargs: Any) -> None:
		self._end_node(run_id, error=False)

	def on_chain_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
		self._end_node(run_id, error=True)

	def _end_node(self, run_id: UUID, error: bool) -> None:
		with self._lock:
			start = self._starts.pop(run_id, None)
			if run_id in self._nodes and start is not None:
				self._nodes[run_id].update(seconds=round(time.perf_counter() - start, 3), error=error)

	def on_chat_model_start(self, serialized: Any, messages: Any, *, run_id: UUID, parent_run_id: UUID | None = None, **kwargs: Any) -> None:
		self._start(run_id, parent_run_id)

	def on_llm_start(self, serialized: Any, prompts: Any, *, run_id: UUID, parent_run_id: UUID | None = None, **kwargs: Any) -> None:
		self._start(run_id, parent_run_id)

	def on_llm_end(self, response: Any, *, run_id: UUID, **kwargs: Any) -> None:
		self._end(run_id, "llm_seconds")

	def on_llm_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
		self._end(run_id, "llm_seconds")

	def on_tool_start(self, serialized: Any, input_str: str, *, run_id: UUID, parent_run_id: UUID | None = None, **kwargs: Any) -> None:
		self._start(run_id, parent_run_id)

	def on_tool_end(self, output: Any, *, run_id: UUID, **kwargs: Any) -> None:
		self._end(run_id, "tool_seconds")

	def on_tool_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
		self._end(run_id, "tool_seconds")
