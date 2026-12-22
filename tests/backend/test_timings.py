"""The node timer on the main graph, with the fake LLM of the graph tests and a search tool that takes a known time."""

import time
import unittest

from langchain_core.tools import tool

from backend.graph.state import GraphInput, GraphResources
from backend.graph.workflow import build_graph
from backend.timings import NodeTimer
from tests.backend.test_graph import SETTINGS, FakeLLM

SEARCH_SECONDS = 0.05


@tool(response_format="content_and_artifact")
def search_ai_act(query: str) -> tuple[str, dict]:
	"""A fake search that takes SEARCH_SECONDS and finds Article 5."""
	time.sleep(SEARCH_SECONDS)
	return "### 5. cikk", {"articles": [{"article": "5", "article_title": "Cím", "score": 0.9, "chunks": []}]}


@tool
def failing_search(query: str) -> str:
	"""A search whose service is down."""
	raise ConnectionError("down")


def timed_run(llm: FakeLLM, search=search_ai_act) -> list[dict]:
	timer = NodeTimer()
	context = GraphResources(llm=llm, tools=[search], settings=SETTINGS)
	try:
		build_graph().invoke(GraphInput(question="Mik a tiltott gyakorlatok?"), {"callbacks": [timer]}, context=context)
	except ConnectionError:
		pass
	return timer.records()


class NodeTimerTest(unittest.TestCase):
	def test_each_node_has_one_finished_record_in_the_order_it_started(self):
		records = timed_run(FakeLLM())
		self.assertEqual([record["node"] for record in records], ["analyse", "research", "answer", "check"])
		self.assertTrue(all(record["parent"] is None and record["seconds"] is not None for record in records))
		starts = [record["start"] for record in records]
		self.assertEqual(starts, sorted(starts))

	def test_the_tool_time_is_counted_in_its_node(self):
		research = next(record for record in timed_run(FakeLLM()) if record["node"] == "research")
		self.assertGreaterEqual(research["tool_seconds"], SEARCH_SECONDS)
		self.assertGreaterEqual(research["seconds"], research["tool_seconds"] + research["llm_seconds"])

	def test_parallel_research_nodes_are_timed_one_by_one(self):
		llm = FakeLLM(analysis={"in_scope": True, "multi_part": True}, sub_questions=["Mi tilos?", "Mikortól?"])
		research = [record for record in timed_run(llm) if record["node"] == "research"]
		self.assertEqual(len(research), 2)
		self.assertTrue(all(record["tool_seconds"] >= SEARCH_SECONDS for record in research))

	def test_a_retried_answer_is_timed_twice(self):
		records = timed_run(FakeLLM(answers=["A 6. cikk szerint tilos.", "Az 5. cikk szerint tilos."]))
		self.assertEqual([record["node"] for record in records], ["analyse", "research", "answer", "check", "answer", "check"])

	def test_the_node_that_failed_is_marked(self):
		records = timed_run(FakeLLM(calls={"Mik a tiltott gyakorlatok?": [{"name": "failing_search", "args": {"query": "x"}}]}), failing_search)
		self.assertEqual([(record["node"], record["error"]) for record in records], [("analyse", False), ("research", True)])


if __name__ == "__main__":
	unittest.main()
