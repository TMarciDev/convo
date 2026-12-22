"""The MCP server over HTTP, with an MCP client, the fake LLM and search of the graph tests, and a temporary serving config."""

import asyncio
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import uvicorn
import yaml
from mcp import Client

from backend.graph.state import GraphResources
from backend.mcp_server import mcp_app
from backend.tools.calculate_max_fine import fine_tool
from tests.backend.test_graph import FINE_ENTRIES, SETTINGS, FakeLLM, search_ai_act


class McpTest(unittest.TestCase):
	def setUp(self):
		root = Path(self.enterContext(tempfile.TemporaryDirectory()))
		(root / "experiments" / "serving").mkdir(parents=True)
		(root / "experiments" / "active.txt").write_text("test\n", encoding="utf-8")
		(root / "experiments" / "serving" / "test.yaml").write_text(yaml.safe_dump({"run": "r", **SETTINGS}), encoding="utf-8")
		(root / "runs" / "r").mkdir(parents=True)
		(root / "runs" / "r" / "ingest.yaml").write_text("embedding: {}\n", encoding="utf-8")
		self.llm = FakeLLM()
		self.enterContext(patch("shared.paths.EXPERIMENTS_DIR", root / "experiments"))
		self.enterContext(patch("shared.paths.RUNS_DIR", root / "runs"))
		self.enterContext(patch("backend.runtime.resources",
			lambda config: GraphResources(llm=self.llm, tools=[search_ai_act, fine_tool(FINE_ENTRIES, SETTINGS)], settings=SETTINGS)))

		server = uvicorn.Server(uvicorn.Config(mcp_app(), host="127.0.0.1", port=0, log_level="warning"))
		thread = threading.Thread(target=server.run)
		thread.start()
		self.addCleanup(thread.join)
		self.addCleanup(setattr, server, "should_exit", True)
		while not server.started:
			time.sleep(0.05)
		port = server.servers[0].sockets[0].getsockname()[1]
		self.url = f"http://127.0.0.1:{port}/mcp"

	def call(self, name: str, args: dict):
		async def run():
			async with Client(self.url) as client:
				return await client.call_tool(name, args)
		return asyncio.run(run())

	def test_the_tools_are_listed_as_the_llm_sees_them(self):
		async def run():
			async with Client(self.url) as client:
				return await client.list_tools()
		tools = {tool.name: tool for tool in asyncio.run(run()).tools}
		self.assertEqual(sorted(tools), ["ask", "calculate_max_fine", "search_ai_act"])
		self.assertEqual(tools["ask"].description, SETTINGS["tools"]["ask"]["description"])
		self.assertEqual(tools["ask"].input_schema["properties"]["question"]["description"], SETTINGS["tools"]["ask"]["args"]["question"])
		fine = tools["calculate_max_fine"]
		self.assertIn("- prohibited_practice: Tiltott gyakorlat (99. cikk (3))", fine.description or "")
		self.assertEqual(fine.input_schema["properties"]["tier_id"]["enum"], ["prohibited_practice", "incorrect_information"])

	def test_search_returns_the_text_and_the_articles(self):
		result = self.call("search_ai_act", {"query": "tiltott gyakorlatok"})
		self.assertFalse(result.is_error)
		self.assertEqual(result.content[0].text, "### 5. cikk")  # type: ignore[union-attr]
		self.assertEqual(result.structured_content["articles"][0]["article"], "5")  # type: ignore[index]

	def test_the_fine_is_calculated(self):
		result = self.call("calculate_max_fine", {"tier_id": "prohibited_practice", "company_size": "large", "turnover_eur": 2e9})
		self.assertFalse(result.is_error)
		self.assertEqual(result.structured_content["max_fine_eur"], 140_000_000)  # type: ignore[index]

	def test_a_missing_turnover_is_named(self):
		result = self.call("calculate_max_fine", {"tier_id": "prohibited_practice", "company_size": "sme"})
		self.assertEqual(result.structured_content["missing"], ["turnover_eur"])  # type: ignore[index]

	def test_an_unknown_tier_is_an_error_that_lists_the_tiers(self):
		result = self.call("calculate_max_fine", {"tier_id": "nincs"})
		self.assertTrue(result.is_error)
		self.assertIn("prohibited_practice", result.content[0].text)  # type: ignore[union-attr]

	def test_ask_returns_the_answer_its_sources_and_timed_steps(self):
		result = self.call("ask", {"question": "Mik a tiltott gyakorlatok?"})
		answer = result.structured_content
		assert isinstance(answer, dict)
		self.assertEqual(result.content[0].text, "Az 5. cikk (1) bekezdése szerint tilos.")  # type: ignore[union-attr]
		self.assertEqual((answer["route"], answer["check"]["unsupported"]), ("single", []))
		self.assertEqual([source["article"] for source in answer["sources"]], ["5"])
		self.assertEqual([step["node"] for step in answer["steps"]], ["analyse", "research", "answer", "check"])
		seconds = [step["seconds"] for step in answer["steps"]]
		self.assertEqual(seconds, sorted(seconds))
		self.assertEqual([timing["node"] for timing in answer["timings"]], ["analyse", "research", "answer", "check"])
		self.assertTrue(all(timing["seconds"] is not None for timing in answer["timings"]))

	def test_an_unknown_tool_is_an_error(self):
		result = self.call("nincs", {})
		self.assertTrue(result.is_error)
		self.assertEqual(result.content[0].text, "Nincs ilyen eszköz: nincs")  # type: ignore[union-attr]

	def test_a_failed_run_is_an_error(self):
		with patch("backend.runtime.resources", side_effect=KeyError("run")):
			result = self.call("ask", {"question": "Mik a tiltott gyakorlatok?"})
		self.assertTrue(result.is_error)
		self.assertEqual(result.content[0].text, "KeyError: 'run'")  # type: ignore[union-attr]


if __name__ == "__main__":
	unittest.main()
