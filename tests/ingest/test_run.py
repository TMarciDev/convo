"""The parts of a run and the whole graph, with no network: a temporary folder, an in-memory Chroma, a fake embedder and a fake LLM."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import chromadb
import yaml
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel, Field

from ingest import config, download
from ingest.chunking import ActTitle, load_articles
from ingest.graph.nodes.analyse import question_count
from ingest.graph.nodes.validate import mismatches, numbers_in, paragraph_label
from ingest.graph.state import Resources
from ingest.graph.workflow import build_graph
from ingest.store import chunk_records, embedded_text, ensure_new, write_archive, write_collection
from shared import paths
from shared.toolbox_schema.kinds.base import ToolKind
from tests.ingest.test_chunking import SAMPLE, load_sample

CONFIG = """\
embedding:
  model: fake
chunking:
  celex: X
  language: HU
  limit: 45
analysis:
  attempts: 1
  validation_retries: 1
  questions: {per_block: 2, block_tokens: 100, min: 2, max: 6}
  prompt: "{act_title} {formal} {everyday} {article}"
  correction_prompt: "javítás {act_title} {article} {entries} {error}"
  schema: {}
"""
QUESTIONS = {"per_block": 2, "block_tokens": 500, "min": 2, "max": 10}
TITLE = (
	'<p class="title-doc-first">AZ EURÓPAI PARLAMENT ÉS A TANÁCS (EU) 2024/1 RENDELETE</p>'
	'<p class="title-doc-first">(2024. január 1.)</p>'
	'<p class="title-doc-first">a mintákról (minta rendelet)</p>'
)
SECOND_ARTICLE = (
	'<div class="eli-subdivision" id="art_5"><p class="title-article-norm">5. cikk</p>'
	'<div class="eli-title"><p class="stitle-article-norm">Másik</p></div>'
	'<p class="norm">Rövid szöveg.</p></div>'
)


class Fine(ToolKind):
	"""A tool kind for the tests."""

	source: str
	amount: int

	def cited_numbers(self) -> list[tuple[str, float]]:
		return [(self.source, self.amount)]


class FakeLLM(BaseChatModel):
	"""Writes five questions of each kind, numbered by article, and a Fine entry for an article that mentions a fine.

	Each call that asks for Fine entries takes the next of `amounts` (the last one repeats) and records its prompt.
	"""

	amounts: list[int] = Field(default_factory=lambda: [7])
	prompts: list[str] = Field(default_factory=list)

	def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
		return ChatResult(generations=[ChatGeneration(message=AIMessage(content=""))])

	@property
	def _llm_type(self) -> str:
		return "fake"

	def with_structured_output(self, schema: type[BaseModel], *, include_raw=False, **kwargs):  # type: ignore[override]
		def answer(prompt) -> BaseModel:
			text = prompt.to_string()
			number = text.split("cikk")[0].split()[-1].rstrip(".")
			fields: dict[str, list] = {}
			if "formal" in schema.model_fields:
				fields["formal"] = [f"{number} formális {index}?" for index in range(5)]
				fields["everyday"] = [f"{number} hétköznapi {index}?" for index in range(5)]
			if "fine" in schema.model_fields and "bírság" in text:
				self.prompts.append(text)
				amount = self.amounts[min(len(self.prompts), len(self.amounts)) - 1]
				fields["fine"] = [Fine(source="(1)", amount=amount)]
			return schema(**fields)
		return RunnableLambda(answer)


def resources(client, kinds=None, llm=None) -> Resources:
	return Resources(client, DeterministicFakeEmbedding(size=8), len, llm or FakeLLM(), kinds or {})


class RunTest(unittest.TestCase):
	def setUp(self):
		folder = tempfile.TemporaryDirectory()
		self.addCleanup(folder.cleanup)
		self.folder = Path(folder.name)
		self.records = chunk_records("X", "Az X rendelet", [load_sample()], len, 45)

	def test_config_is_named_by_its_run(self):
		(self.folder / "test-512.yaml").write_text(CONFIG, encoding="utf-8")
		with mock.patch.object(config, "INGEST_DIR", self.folder):
			loaded = config.load_config("test-512")
			with self.assertRaises(FileNotFoundError):
				config.load_config("missing")
		self.assertEqual(loaded.run, "test-512")
		self.assertEqual(loaded.text, CONFIG)
		self.assertEqual(loaded.settings["chunking"]["celex"], "X")

	def test_fetch_uses_a_downloaded_act(self):
		(self.folder / "X_HU.html").write_text("<html></html>", encoding="utf-8")
		with mock.patch.object(download, "DATA_DIR", self.folder), \
				mock.patch.object(download, "resolve_celex", side_effect=AssertionError("no download")):
			self.assertEqual(download.fetch("X", "HU"), self.folder / "X_HU.html")

	def test_records_carry_their_path(self):
		self.assertEqual([record["id"] for record in self.records], ["X:4a:1", "X:4a:2", "X:4a:3", "X:4a:4"])
		first = self.records[0]
		self.assertEqual(first["path"], {"act": "X", "act_title": "Az X rendelet", "divisions": ["I. FEJEZET – RENDELKEZÉSEK"]})
		self.assertEqual(first["refs"], ["(1) a)"])
		self.assertTrue(embedded_text(first).startswith("Az X rendelet\nI. FEJEZET – RENDELKEZÉSEK\n4a. cikk – Minta\n"))

	def test_collection_and_archive(self):
		client = chromadb.EphemeralClient()
		write_collection(client, "chunks-test", DeterministicFakeEmbedding(size=8), {"embedding_model": "fake"},
			ids=[record["id"] for record in self.records],
			texts=[embedded_text(record) for record in self.records],
			metadatas=[{"refs": ", ".join(record["refs"])} for record in self.records],
		)
		collection = client.get_collection("chunks-test")
		self.assertEqual(collection.count(), len(self.records))
		self.assertEqual(collection.metadata["embedding_model"], "fake")
		metadatas = collection.get(ids=["X:4a:1"])["metadatas"]
		assert metadatas is not None
		self.assertEqual(metadatas[0]["refs"], "(1) a)")

		with mock.patch.object(paths, "RUNS_DIR", self.folder):
			with self.assertRaises(FileExistsError):
				ensure_new(client, "test", ["questions-test", "chunks-test"])
			questions = [{"id": "X:4a:q1", "article": "4a", "kind": "formal", "question": "Mi tilos?"}]
			entries = [{"kind": "fine", "article": "4a", "data": {"source": "(1)", "amount": 7}}]
			archive = write_archive(
				"test", CONFIG, "X", ActTitle("Az X rendelet hosszan", "Az X rendelet"), self.records, questions, entries
			)
			with self.assertRaises(FileExistsError):
				ensure_new(client, "test", ["chunks-other"])
		lines = (archive / "chunks.jsonl").read_text(encoding="utf-8").splitlines()
		self.assertEqual([json.loads(line) for line in lines], self.records)
		lines = (archive / "questions.jsonl").read_text(encoding="utf-8").splitlines()
		self.assertEqual([json.loads(line) for line in lines], questions)
		self.assertEqual((archive / "ingest.yaml").read_text(encoding="utf-8"), CONFIG)
		act = json.loads((archive / "act.json").read_text(encoding="utf-8"))
		self.assertEqual(act, {"celex": "X", "title": "Az X rendelet hosszan", "short_title": "Az X rendelet"})
		toolbox = yaml.safe_load((archive / "toolbox.yaml").read_text(encoding="utf-8"))
		self.assertEqual(toolbox, [{"kind": "fine", "article": "4a", "reviewed": False, "data": {"source": "(1)", "amount": 7}}])
		client.delete_collection("chunks-test")


class QuestionCountTest(unittest.TestCase):
	def test_two_per_started_block_between_the_bounds(self):
		counts = [question_count(tokens, QUESTIONS) for tokens in (1, 500, 501, 1000, 2400, 2501, 10_000)]
		self.assertEqual(counts, [2, 2, 4, 4, 10, 10, 10])


class GraphTest(unittest.TestCase):
	def setUp(self):
		folder = tempfile.TemporaryDirectory()
		self.addCleanup(folder.cleanup)
		self.folder = Path(folder.name)
		self.source = self.folder / "X_HU.html"
		self.source.write_text(
			f'<html><head><meta charset="utf-8"/></head><body>{TITLE}{SAMPLE}{SECOND_ARTICLE}</body></html>',
			encoding="utf-8",
		)
		self.client = chromadb.EphemeralClient()
		for collection in self.client.list_collections():
			self.client.delete_collection(collection.name)

	def build(self, run: str, config: str, kinds=None, llm=None) -> dict:
		with mock.patch.object(download, "DATA_DIR", self.folder), \
				mock.patch.object(paths, "RUNS_DIR", self.folder / "runs"):
			return build_graph().invoke(
				{"run": run, "settings": yaml.safe_load(config), "config_text": config},
				context=resources(self.client, kinds, llm),
			)

	def mention_a_fine(self):
		"""Article 5 gets a paragraph (1) that sets a fine of 7."""
		paragraph = '<div class="norm"><span class="no-parag">(1) </span><div class="norm inline-element">A bírság 7 euró.</div></div>'
		source = self.source.read_text(encoding="utf-8").replace('<p class="norm">Rövid szöveg.</p>', paragraph)
		self.source.write_text(source, encoding="utf-8")

	def test_graph_builds_a_run(self):
		articles = load_articles(self.source)
		expected = chunk_records("X", "(EU) 2024/1 rendelet (minta rendelet)", articles, len, 45)
		settings = yaml.safe_load(CONFIG)["analysis"]["questions"]
		counts = {article.number: question_count(len(article.text), settings) for article in articles}
		self.assertEqual(counts, {"4a": 4, "5": 2})  # the fake counts characters as tokens

		result = self.build("graph-test", CONFIG, {"fine": Fine})
		archive = Path(result["archive"])
		lines = (archive / "chunks.jsonl").read_text(encoding="utf-8").splitlines()
		self.assertEqual([json.loads(line) for line in lines], expected)
		self.assertEqual([record["article"] for record in expected][-1], "5")
		collection = self.client.get_collection("chunks-graph-test")
		self.assertEqual(collection.count(), len(expected))
		self.assertEqual(collection.metadata["run"], "graph-test")

		questions = [json.loads(line) for line in (archive / "questions.jsonl").read_text(encoding="utf-8").splitlines()]
		self.assertEqual([question["article"] for question in questions], ["4a"] * 4 + ["5"] * 2)
		self.assertEqual([question["kind"] for question in questions[:4]], ["formal"] * 2 + ["everyday"] * 2)
		self.assertEqual(questions[0], {"id": "X:4a:q1", "article": "4a", "kind": "formal", "question": "4a formális 0?"})
		self.assertEqual(questions[-1]["id"], "X:5:q2")
		collection = self.client.get_collection("questions-graph-test")
		self.assertEqual(collection.count(), len(questions))
		metadatas = collection.get(ids=["X:5:q2"])["metadatas"]
		assert metadatas is not None
		self.assertEqual(metadatas[0], {"article": "5", "kind": "everyday"})

		self.assertEqual(result["tool_entries"], [])  # the sample mentions no fine

	def test_only_the_listed_articles(self):
		config = CONFIG.replace("  limit: 45\n", "  limit: 45\n  articles: [5]\n")
		result = self.build("mini-test", config)
		self.assertEqual([article.number for article in result["articles"]], ["5"])
		self.assertEqual({record["article"] for record in result["chunks"]}, {"5"})
		self.assertEqual({record["article"] for record in result["questions"]}, {"5"})
		self.assertEqual(self.client.get_collection("chunks-mini-test").count(), len(result["chunks"]))
		self.assertEqual(self.client.get_collection("questions-mini-test").count(), 2)

		with self.assertRaisesRegex(ValueError, "no article 7"):
			self.build("missing-test", CONFIG.replace("  limit: 45\n", "  limit: 45\n  articles: [5, 7]\n"))

	def test_tool_entries_of_each_kind(self):
		self.mention_a_fine()
		llm = FakeLLM()
		result = self.build("tools-test", CONFIG, {"fine": Fine}, llm)
		entry = {"kind": "fine", "article": "5", "data": {"source": "(1)", "amount": 7}}
		self.assertEqual(result["tool_entries"], [entry])
		self.assertEqual(len(llm.prompts), 1)  # no correction needed
		toolbox = yaml.safe_load((Path(result["archive"]) / "toolbox.yaml").read_text(encoding="utf-8"))
		self.assertEqual(toolbox, [{**entry, "reviewed": False}])

	def test_a_mismatch_is_corrected_on_retry(self):
		self.mention_a_fine()
		llm = FakeLLM(amounts=[8, 7])
		result = self.build("retry-test", CONFIG, {"fine": Fine}, llm)
		self.assertEqual(result["tool_entries"], [{"kind": "fine", "article": "5", "data": {"source": "(1)", "amount": 7}}])
		self.assertEqual(len(llm.prompts), 2)
		self.assertIn("javítás", llm.prompts[1])  # the correction prompt
		self.assertIn("8 is not in paragraph (1)", llm.prompts[1])
		self.assertIn("amount: 8", llm.prompts[1])  # the entry that failed
		self.assertEqual({record["article"] for record in result["questions"]}, {"4a", "5"})  # the questions stay
		self.assertEqual(len([record for record in result["questions"] if record["article"] == "5"]), 2)

	def test_a_mismatch_after_the_last_retry_stops_the_run(self):
		self.mention_a_fine()
		llm = FakeLLM(amounts=[8])
		with self.assertRaisesRegex(ValueError, r"Article 5: .* after 1 corrections: fine: 8 is not in paragraph \(1\)"):
			self.build("failed-test", CONFIG, {"fine": Fine}, llm)
		self.assertEqual(len(llm.prompts), 2)
		self.assertFalse((self.folder / "runs" / "failed-test").exists())
		self.assertNotIn("chunks-failed-test", [collection.name for collection in self.client.list_collections()])

	def test_validation_of_paragraphs_and_numbers(self):
		article = load_sample()
		runtime = mock.Mock(context=resources(None, {"fine": Fine}))
		self.assertEqual(mismatches({"kind": "fine", "data": {"source": "(2)", "amount": 10}}, article, runtime), [])
		self.assertEqual(
			mismatches({"kind": "fine", "data": {"source": "(9)", "amount": 1}}, article, runtime),
			["fine: the article has no paragraph (9); its paragraphs are (1), (2)"],
		)
		self.assertEqual(numbers_in("legfeljebb 35\u00a0000\u00a0000 EUR vagy 7 %, illetve 7,5"), {35_000_000, 7, 7.5})
		self.assertEqual([paragraph_label(cited) for cited in ("(6a)", "3", "99. cikk (3)")], ["(6a)", "(3)", "(3)"])


if __name__ == "__main__":
	unittest.main()
