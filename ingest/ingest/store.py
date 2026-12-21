"""Turn chunks into records, embed records into Chroma collections and write the run archive."""

import json
from collections.abc import Callable
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings

from ingest.chunking import ActTitle, Article, chunk_article

RUNS_DIR = Path("data/runs")  # relative to the repository root, or /app in the container


def chunk_records(
	celex: str, act_title: str, articles: list[Article], size: Callable[[str], int], limit: int
) -> list[dict]:
	"""One record per chunk, with its path: the act (its short title), the divisions and the article."""
	records = []
	for article in articles:
		for number, chunk in enumerate(chunk_article(article, size, limit), start=1):
			records.append({
				"id": f"{celex}:{article.number}:{number}",
				"path": {"act": celex, "act_title": act_title, "divisions": chunk.divisions},
				"article": chunk.article,
				"article_title": chunk.title,
				"refs": chunk.refs,
				"text": chunk.text,
			})
	return records


def embedded_text(record: dict) -> str:
	"""What gets embedded: the act's title and the divisions, then the chunk."""
	path = record["path"]
	return "\n".join([path["act_title"], *path["divisions"], record["text"]])


def ensure_new(client, run: str, collections: list[str]) -> None:
	"""Refuse to overwrite an existing run archive or collection."""
	if (RUNS_DIR / run).exists():
		raise FileExistsError(f"the run archive {RUNS_DIR / run} already exists; choose a new run name")
	existing = {collection.name for collection in client.list_collections()}
	for collection in collections:
		if collection in existing:
			raise FileExistsError(f"the collection {collection} already exists; choose a new run name")


def write_collection(
	client, name: str, embeddings: Embeddings, metadata: dict, *, ids: list[str], texts: list[str], metadatas: list[dict]
) -> None:
	"""Embed the texts into a new collection. A failed run leaves no collection behind."""
	store = Chroma(
		collection_name=name,
		client=client,
		embedding_function=embeddings,
		collection_metadata={"hnsw:space": "cosine", **metadata},
	)
	try:
		if ids:
			store.add_texts(texts, metadatas=metadatas, ids=ids)
	except BaseException:
		client.delete_collection(name)
		raise


def write_jsonl(path: Path, records: list[dict]) -> None:
	with open(path, "w", encoding="utf-8", newline="\n") as file:
		for record in records:
			file.write(json.dumps(record, ensure_ascii=False) + "\n")


def write_archive(
	run: str, config_text: str, celex: str, title: ActTitle, chunks: list[dict], questions: list[dict]
) -> Path:
	folder = RUNS_DIR / run
	folder.mkdir(parents=True)
	(folder / "ingest.yaml").write_text(config_text, encoding="utf-8")
	act = {"celex": celex, "title": title.full, "short_title": title.short}
	(folder / "act.json").write_text(json.dumps(act, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
	write_jsonl(folder / "chunks.jsonl", chunks)
	write_jsonl(folder / "questions.jsonl", questions)
	return folder
