import unittest
import uuid

import chromadb
from langchain_core.embeddings import Embeddings

from backend.rag.nodes.assemble import by_article, within_cap, without_contained
from backend.rag.state import RagResources
from backend.rag.workflow import build_graph
from backend.records import ChunkRecord, Hit
from backend.tools.search_ai_act import search_tool
from tests.backend.test_graph import SETTINGS

VOCABULARY = ["tiltott", "gyakorlat", "bírság", "kockázat", "fogalom"]


class KeywordEmbedding(Embeddings):
	"""A fake embedder: how often each vocabulary word appears, so the tests control the ranking."""

	def embed_documents(self, texts: list[str]) -> list[list[float]]:
		return [self.embed_query(text) for text in texts]

	def embed_query(self, text: str) -> list[float]:
		lower = text.lower()
		return [float(lower.count(word)) + 0.01 for word in VOCABULARY]


def record(article: str, number: int, text: str, title: str = "Cím") -> ChunkRecord:
	return {
		"id": f"X:{article}:{number}",
		"path": {"act": "X", "act_title": "Minta rendelet", "divisions": ["I. FEJEZET"]},
		"article": article,
		"article_title": title,
		"refs": [f"({number})"],
		"text": text,
	}


def hit(article: str, number: int, text: str, score: float) -> Hit:
	return Hit(**record(article, number, text), score=score)


def words(text: str) -> int:
	return len(text.split())


class AssembleTest(unittest.TestCase):
	def test_groups_by_article_with_best_score_first(self):
		hits = [hit("5", 2, "b", 0.9), hit("3", 1, "c", 0.8), hit("5", 1, "a", 0.7)]
		articles = by_article(hits)
		self.assertEqual([a["article"] for a in articles], ["5", "3"])
		self.assertEqual(articles[0]["score"], 0.9)
		self.assertEqual([c["id"] for c in articles[0]["chunks"]], ["X:5:1", "X:5:2"])  # the act's order

	def test_chunks_in_act_order_past_nine(self):
		articles = by_article([hit("3", 10, "a", 0.9), hit("3", 9, "b", 0.8)])
		self.assertEqual([c["id"] for c in articles[0]["chunks"]], ["X:3:9", "X:3:10"])

	def test_drops_hit_inside_higher_ranked_one(self):
		hits = [hit("5", 1, "egy kettő három", 0.9), hit("6", 1, "kettő", 0.8), hit("7", 1, "négy", 0.7)]
		self.assertEqual([h["article"] for h in without_contained(hits)], ["5", "7"])

	def test_keeps_higher_ranked_hit_inside_lower_one(self):
		hits = [hit("6", 1, "kettő", 0.9), hit("5", 1, "egy kettő három", 0.8)]
		self.assertEqual(len(without_contained(hits)), 2)

	def test_cap_skips_what_does_not_fit_and_keeps_a_shorter_one(self):
		hits = [hit("1", 1, "a b c", 0.9), hit("2", 1, "a b c d", 0.8), hit("3", 1, "a b", 0.7)]
		kept, tokens = within_cap(hits, words, 5)
		self.assertEqual([h["article"] for h in kept], ["1", "3"])
		self.assertEqual(tokens, 5)

	def test_cap_counts_exactly_to_the_limit(self):
		kept, tokens = within_cap([hit("1", 1, "a b", 0.9), hit("2", 1, "a b c", 0.8)], words, 5)
		self.assertEqual((len(kept), tokens), (2, 5))
		kept, tokens = within_cap([hit("1", 1, "a b c d e f", 0.9)], words, 5)
		self.assertEqual((kept, tokens), ([], 0))


CHUNKS = [
	record("3", 1, "3. cikk – Fogalmak\n(1) fogalom fogalom", "Fogalmak"),
	record("5", 1, "5. cikk – Tiltott gyakorlatok\n(1) tiltott gyakorlat tiltott", "Tiltott gyakorlatok"),
	record("5", 2, "5. cikk – Tiltott gyakorlatok\n(2) tiltott", "Tiltott gyakorlatok"),
	record("99", 1, "99. cikk – Szankciók\n(1) bírság bírság tiltott", "Szankciók"),
]


class RagGraphTest(unittest.TestCase):
	def setUp(self):
		self.client = chromadb.EphemeralClient()
		self.collection = f"chunks-test-{uuid.uuid4().hex}"
		embeddings = KeywordEmbedding()
		self.client.create_collection(self.collection, metadata={"hnsw:space": "cosine"}).add(
			ids=[c["id"] for c in CHUNKS],
			embeddings=embeddings.embed_documents([c["text"] for c in CHUNKS]),  # type: ignore[arg-type]
			documents=[c["text"] for c in CHUNKS],
		)
		self.context = RagResources(
			client=self.client, collection=self.collection, chunks={c["id"]: c for c in CHUNKS},
			embeddings=embeddings, count_tokens=words, top_k=3, token_cap=100,
		)

	def tearDown(self):
		self.client.delete_collection(self.collection)

	def test_query_finds_the_article_and_groups_its_chunks(self):
		result = build_graph().invoke({"query": "tiltott gyakorlat"}, context=self.context)
		articles = result["articles"]
		self.assertEqual(articles[0]["article"], "5")
		self.assertEqual([c["id"] for c in articles[0]["chunks"]], ["X:5:1", "X:5:2"])
		self.assertEqual(sum(len(a["chunks"]) for a in articles), 3)  # top-k
		self.assertGreater(articles[0]["score"], articles[-1]["score"])
		self.assertEqual(result["tokens"], sum(words(c["text"]) for a in articles for c in a["chunks"]))
		self.assertNotIn("hits", result)  # only the output reaches the caller

	def test_token_cap_applies_to_the_whole_result(self):
		self.context.token_cap = 8
		result = build_graph().invoke({"query": "tiltott gyakorlat"}, context=self.context)
		self.assertLessEqual(result["tokens"], 8)

	def test_tool_gives_text_to_the_llm_and_the_articles_as_artifact(self):
		message = search_tool(self.context, SETTINGS).invoke(
			{"type": "tool_call", "id": "1", "name": "search_ai_act", "args": {"query": "tiltott gyakorlat"}}
		)
		self.assertIn("### 5. cikk – Tiltott gyakorlatok", message.content)
		self.assertIn("[X:5:1] Hivatkozások: (1)", message.content)
		self.assertEqual(message.artifact["articles"][0]["article"], "5")


if __name__ == "__main__":
	unittest.main()
