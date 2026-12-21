"""Build one run with the ingest graph, from experiments/ingest/<run>.yaml, traced in Phoenix.

Run with: docker compose run --rm ingest <run>
"""

import argparse
import os
import sys
from urllib.parse import urlsplit
from urllib.request import urlopen

import chromadb
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from phoenix.otel import register
from pydantic import SecretStr
from tokenizers import Tokenizer

from ingest.config import load_config
from ingest.graph.state import Resources
from ingest.graph.workflow import build_graph
from ingest.store import ensure_new
from shared.toolbox_schema.kinds import KINDS


def require_phoenix(endpoint: str) -> None:
	"""Stop before the run if Phoenix is not up, so that no run goes untraced."""
	parts = urlsplit(endpoint)
	health = f"{parts.scheme}://{parts.netloc}/healthz"
	try:
		with urlopen(health, timeout=5):
			pass
	except OSError as error:
		raise RuntimeError(
			f"Phoenix is not reachable at {health} ({error}); start it with `docker compose up -d phoenix` and wait until it opens"
		) from error


def main(argv=None):
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("run", help="the run's name, which is the name of its ingest config")
	args = parser.parse_args(argv)

	config = load_config(args.run)
	embedding = config.settings["embedding"]
	analysis = config.settings["analysis"]
	print(f"Building run {config.run}")

	endpoint = os.environ["PHOENIX_COLLECTOR_ENDPOINT"]
	require_phoenix(endpoint)
	client = chromadb.HttpClient(host=os.environ["CHROMA_HOST"], port=int(os.environ["CHROMA_PORT"]))
	ensure_new(client, config.run, [f"chunks-{config.run}", f"questions-{config.run}"])

	register(project_name="ingest", endpoint=endpoint, auto_instrument=True)
	tokenizer = Tokenizer.from_pretrained(embedding["tokenizer"])
	resources = Resources(
		client=client,
		embeddings=OpenAIEmbeddings(
			model=embedding["model"],
			base_url=embedding["base_url"],
			api_key=SecretStr(os.environ["EMBEDDING_API_KEY"]),
			check_embedding_ctx_length=False,  # send text, not OpenAI token ids
			chunk_size=25,  # Cloudflare sometimes rejects a large batch as "input too big"
		),
		count_tokens=lambda text: len(tokenizer.encode(text).ids),
		llm=ChatOpenAI(
			model=analysis["model"],
			base_url=analysis["base_url"],
			api_key=SecretStr(os.environ["LLM_API_KEY"]),
			temperature=analysis["temperature"],
			max_completion_tokens=analysis["max_tokens"],
			max_retries=3,
		),
		kinds=KINDS,
	)
	result = build_graph().invoke(
		{"run": config.run, "settings": config.settings, "config_text": config.text},
		{"run_name": f"ingest {config.run}", "max_concurrency": analysis["max_concurrency"]},
		context=resources,
	)
	print(f"{len(result['articles'])} articles from {result['source']}")
	print(f"{len(result['chunks'])} chunks embedded into chunks-{config.run}")
	print(f"{len(result['questions'])} questions embedded into questions-{config.run}")
	print(f"{len(result['tool_entries'])} tool entries, validated, in toolbox.yaml for review")
	print(f"Archived in {result['archive']}")
	return 0


if __name__ == "__main__":
	sys.exit(main())
