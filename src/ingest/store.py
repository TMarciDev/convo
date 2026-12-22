"""Turn chunks into records, embed records into Chroma collections and write the run archive."""

import json
import logging
from collections.abc import Callable
from pathlib import Path

import yaml
from chromadb.api import ClientAPI
from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings

from ingest.chunking import ActTitle, Article, chunk_article
from shared import paths
from shared.log import Progress

BATCH = 100  # texts per add_texts call, so that the embedding logs its progress
logger = logging.getLogger(__name__)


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


def ensure_new(client: ClientAPI, run: str, collections: list[str]) -> None:
	"""Refuse to overwrite an existing run archive or collection."""
	logger.info("Checking that the run %s is new", run)
	folder = paths.RUNS_DIR / run
	if folder.exists():
		raise FileExistsError(f"the run archive {folder} already exists; choose a new run name")
	existing = {collection.name for collection in client.list_collections()}
	for collection in collections:
		if collection in existing:
			raise FileExistsError(f"the collection {collection} already exists; choose a new run name")


def write_collection(
	client: ClientAPI, name: str, embeddings: Embeddings, metadata: dict, *, ids: list[str], texts: list[str], metadatas: list[dict]
) -> None:
	"""Embed the texts into a new collection. A failed run leaves no collection behind."""
	store = Chroma(
		collection_name=name,
		client=client,
		embedding_function=embeddings,
		collection_metadata={"hnsw:space": "cosine", **metadata},
	)
	progress = Progress(__name__, f"Embedding into {name}")
	progress.start(len(ids))
	try:
		for start in range(0, len(ids), BATCH):
			end = start + BATCH
			store.add_texts(texts[start:end], metadatas=metadatas[start:end], ids=ids[start:end])
			progress.advance(f"up to {ids[min(end, len(ids)) - 1]}", count=len(ids[start:end]))
	except BaseException:
		logger.error("Embedding into %s failed; deleting the collection", name)
		client.delete_collection(name)
		raise


def write_jsonl(path: Path, records: list[dict]) -> None:
	with open(path, "w", encoding="utf-8", newline="\n") as file:
		for record in records:
			file.write(json.dumps(record, ensure_ascii=False) + "\n")


TOOLBOX_HEADER = """\
# The tool entries the LLM extracted, checked by the validate node. The backend uses only the reviewed ones:
# check each entry against the article, correct it if needed, then set reviewed: true.
"""


def toolbox_entries(entries: list[dict]) -> list[dict]:
	"""The entries as toolbox.yaml holds them: none reviewed yet."""
	return [{"kind": entry["kind"], "article": entry["article"], "reviewed": False, "data": entry["data"]} for entry in entries]


def write_archive(
	run: str, config_text: str, celex: str, title: ActTitle, chunks: list[dict], questions: list[dict],
	tool_entries: list[dict],
) -> Path:
	"""Write data/runs/<run>/: the ingest config as written, the act's titles, the chunks, the questions and the toolbox."""
	folder = paths.RUNS_DIR / run
	logger.info("Writing the run archive %s", folder)
	folder.mkdir(parents=True)
	(folder / "ingest.yaml").write_text(config_text, encoding="utf-8")
	act = {"celex": celex, "title": title.full, "short_title": title.short}
	(folder / "act.json").write_text(json.dumps(act, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
	write_jsonl(folder / "chunks.jsonl", chunks)
	write_jsonl(folder / "questions.jsonl", questions)
	entries = yaml.safe_dump(toolbox_entries(tool_entries), allow_unicode=True, sort_keys=False, width=120)
	with open(folder / "toolbox.yaml", "w", encoding="utf-8", newline="\n") as file:
		file.write(TOOLBOX_HEADER + entries)
	return folder
