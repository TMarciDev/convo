"""The API with the fake LLM and search of the graph tests, and a temporary serving config."""

import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient
from langchain_core.runnables import RunnableLambda
from starlette.testclient import WebSocketTestSession

from backend.graph.state import GraphResources
from backend.main import app
from backend.records import ResearchRecord
from backend.sources import merge_sources
from backend.tools.calculate_max_fine import fine_tool
from tests.backend.test_graph import FINE_ENTRIES, SETTINGS, FakeLLM, search_ai_act


class WaitingLLM(FakeLLM):
	"""Waits in analyse until as many questions as the barrier's parties are there, so it passes only if they run at once."""

	barrier: Any = None

	def with_structured_output(self, schema, **kwargs):  # type: ignore[override]
		structured = super().with_structured_output(schema, **kwargs)

		def wait(prompt):
			self.barrier.wait(timeout=10)
			return structured.invoke(prompt)

		return RunnableLambda(wait)


def ask(websocket: WebSocketTestSession, question: str) -> list[dict]:
	"""Sends a question and returns the messages up to and including the answer (or the error)."""
	websocket.send_json({"question": question})
	messages = []
	while True:
		messages.append(websocket.receive_json())
		if messages[-1]["type"] in ("answer", "error"):
			return messages


def kinds(messages: list[dict]) -> list[str]:
	"""The messages in short: a node by its name, any other message by its type."""
	return [message.get("node", message["type"]) for message in messages]


class ApiTest(unittest.TestCase):
	def setUp(self):
		root = Path(self.enterContext(tempfile.TemporaryDirectory()))
		self.serving = root / "experiments" / "serving" / "test.yaml"
		self.serving.parent.mkdir(parents=True)
		(root / "experiments" / "active.txt").write_text("test\n", encoding="utf-8")
		self.set_model("model-a")
		(root / "runs" / "r").mkdir(parents=True)
		(root / "runs" / "r" / "ingest.yaml").write_text("embedding: {}\n", encoding="utf-8")

		self.llm: FakeLLM = FakeLLM()
		self.models: list[str] = []  # the LLM model of each question's serving config

		def resources(config) -> GraphResources:
			self.models.append(config.settings["llm"]["model"])
			return GraphResources(llm=self.llm, tools=[search_ai_act, fine_tool(FINE_ENTRIES, SETTINGS)], settings=SETTINGS)

		self.enterContext(patch("shared.paths.EXPERIMENTS_DIR", root / "experiments"))
		self.enterContext(patch("shared.paths.RUNS_DIR", root / "runs"))
		self.enterContext(patch("backend.runtime.resources", resources))
		self.enterContext(patch("backend.main.register"))  # no Phoenix
		self.enterContext(patch("backend.main.MCP_PORT", 0))  # any free port, so a running backend does not get in the way
		self.client = self.enterContext(TestClient(app))  # one event loop for all websockets, as in the server

	def set_model(self, model: str) -> None:
		self.serving.write_text(f"run: r\nllm: {{model: {model}}}\nhistory: {{max_messages: 15, max_chars: 4000}}\n", encoding="utf-8")

	def test_health(self):
		response = self.client.get("/health")
		self.assertEqual((response.status_code, response.json()), (200, {"status": "ok"}))

	def test_nodes_sources_and_answer_tokens_then_the_answer(self):
		with self.client.websocket_connect("/ws") as websocket:
			messages = ask(websocket, "Mik a tiltott gyakorlatok?")
		self.assertEqual(kinds(messages), ["analyse", "research", "sources", "token", "answer", "check", "answer"])
		_, research, sources, token, *_, answer = messages
		self.assertEqual(research["output"]["research"][0]["calls"][0]["artifact"]["articles"][0]["article"], "5")
		self.assertEqual([source["article"] for source in sources["sources"]], ["5"])
		self.assertEqual(token["text"], "Az 5. cikk (1) bekezdése szerint tilos.")
		self.assertEqual(answer["type"], "answer")
		self.assertEqual(answer["answer"], "Az 5. cikk (1) bekezdése szerint tilos.")
		self.assertEqual((answer["route"], answer["check"]["unsupported"]), ("single", []))

	def test_a_rejected_draft_is_followed_by_retry_and_the_new_draft(self):
		self.llm = FakeLLM(answers=["A 6. cikk szerint tilos.", "Az 5. cikk szerint tilos."])
		with self.client.websocket_connect("/ws") as websocket:
			messages = ask(websocket, "Mik a tiltott gyakorlatok?")
		self.assertEqual(kinds(messages)[3:], ["token", "answer", "check", "retry", "token", "answer", "check", "answer"])
		tokens = [message["text"] for message in messages if message["type"] == "token"]
		self.assertEqual(tokens, ["A 6. cikk szerint tilos.", "Az 5. cikk szerint tilos."])
		self.assertEqual(messages[-1]["answer"], "Az 5. cikk szerint tilos.")

	def test_a_refusal_streams_its_tokens_without_sources(self):
		self.llm = FakeLLM(analysis={"in_scope": False, "multi_part": False}, answers=["Ebben nem tudok segíteni."])
		with self.client.websocket_connect("/ws") as websocket:
			messages = ask(websocket, "Mennyi a társasági adó?")
		self.assertEqual(kinds(messages), ["analyse", "token", "refuse", "answer"])
		self.assertEqual(messages[-1]["answer"], "Ebben nem tudok segíteni.")

	def test_two_questions_run_at_the_same_time(self):
		self.llm = WaitingLLM(barrier=threading.Barrier(2))

		def run(question: str) -> list[dict]:
			with self.client.websocket_connect("/ws") as websocket:
				return ask(websocket, question)

		with ThreadPoolExecutor(2) as pool:
			results = list(pool.map(run, ["Mik a tiltott gyakorlatok?", "Mi az alkalmazó kötelezettsége?"]))
		self.assertEqual([messages[-1]["type"] for messages in results], ["answer", "answer"], results)

	def test_a_changed_model_takes_effect_on_the_next_question(self):
		with self.client.websocket_connect("/ws") as websocket:
			ask(websocket, "Mik a tiltott gyakorlatok?")
			self.set_model("model-b")
			ask(websocket, "Mik a tiltott gyakorlatok?")
		self.assertEqual(self.models, ["model-a", "model-b"])

	def test_a_connection_is_one_conversation(self):
		self.llm = FakeLLM(answers=["Az 5. cikk szerint tilos.", "Az 5. cikk szerint kkv-ra is."])
		with self.client.websocket_connect("/ws") as websocket:
			ask(websocket, "Mik a tiltott gyakorlatok?")
			ask(websocket, "És kkv-ra is tiltott?")
		with self.client.websocket_connect("/ws") as websocket:
			ask(websocket, "Mik a tiltott gyakorlatok?")
		first, second, other = (str(messages[0].content) for messages in self.llm.answer_prompts)
		self.assertIn(SETTINGS["templates"]["no_history"], first)
		self.assertIn("Kérdés: Mik a tiltott gyakorlatok?\n\nVálasz: Az 5. cikk szerint tilos.", second)
		self.assertIn(SETTINGS["templates"]["no_history"], other)  # a new connection starts empty

	def test_a_failed_question_is_not_in_the_history(self):
		with self.client.websocket_connect("/ws") as websocket:
			self.serving.write_text("llm: {}\n", encoding="utf-8")  # no run
			ask(websocket, "Hibás kérdés?")
			self.set_model("model-a")
			ask(websocket, "Mik a tiltott gyakorlatok?")
		self.assertIn(SETTINGS["templates"]["no_history"], str(self.llm.answer_prompts[0][0].content))

	def test_an_error_is_sent_and_the_connection_stays_open(self):
		with self.client.websocket_connect("/ws") as websocket:
			self.serving.write_text("llm: {}\n", encoding="utf-8")  # no run
			[error] = ask(websocket, "Mik a tiltott gyakorlatok?")
			self.set_model("model-a")
			answer = ask(websocket, "Mik a tiltott gyakorlatok?")[-1]
		self.assertEqual(error, {"type": "error", "error": "KeyError: 'run'", "timings": []})  # no node had started
		self.assertEqual(answer["type"], "answer")


def search(*articles: tuple[str, float, list[int]]) -> ResearchRecord:
	"""A research record with one search call that found these articles: number, score, chunk numbers."""
	found = [{"article": article, "article_title": "Cím", "score": score,
		"chunks": [{"id": f"x:{article}:{n}", "text": f"{article}/{n}"} for n in chunks]} for article, score, chunks in articles]
	return {"question": "q", "calls": [{"tool": "search_ai_act", "args": {}, "content": "", "artifact": {"articles": found}}]}


class SourcesTest(unittest.TestCase):
	def test_articles_are_merged_across_searches_with_their_best_score_and_all_chunks(self):
		calculator: ResearchRecord = {"question": "q", "calls": [{"tool": "calculate_max_fine", "args": {}, "content": "", "artifact": None}]}
		sources = merge_sources([search(("5", 0.6, [2]), ("26", 0.7, [0])), search(("5", 0.9, [0, 2])), calculator])
		self.assertEqual([(s["article"], s["score"]) for s in sources], [("5", 0.9), ("26", 0.7)])
		self.assertEqual([chunk["id"] for chunk in sources[0]["chunks"]], ["x:5:0", "x:5:2"])


if __name__ == "__main__":
	unittest.main()
