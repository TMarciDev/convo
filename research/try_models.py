"""Try the LLM and the embedding model set in .env with one small Hungarian request each.

Both use the OpenAI-compatible API, so switching between cloud and local Ollama only
changes .env. Run from the repository root: python research/try_models.py
"""

import math
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path

import httpx2
from dotenv import load_dotenv
from openai import DefaultHttpxClient, OpenAI, OpenAIError

QUESTION = "Milyen AI-rendszerek tilosak?"
RELATED = "Tiltott mesterségesintelligencia-gyakorlatok"
UNRELATED = "Holnap esni fog az eső."


def make_client(prefix: str) -> OpenAI:
	"""Create a client from the <prefix>_BASE_URL and <prefix>_API_KEY settings."""
	return OpenAI(
		base_url=os.environ[f"{prefix}_BASE_URL"],
		api_key=os.environ[f"{prefix}_API_KEY"],
		# Local models can be slow to load and answer on a laptop.
		timeout=300,
		max_retries=0,
		# Use IPv4 only: where IPv6 is broken, each IPv6 address has to time out first.
		http_client=DefaultHttpxClient(transport=httpx2.HTTPTransport(local_address="0.0.0.0")),
	)


def try_llm() -> str:
	response = make_client("LLM").chat.completions.create(
		model=os.environ["LLM_MODEL"],
		messages=[{"role": "user", "content": "Egy mondatban, magyarul: mi az EU AI Act célja?"}],
	)
	return response.choices[0].message.content or "(empty answer)"


def try_embedding() -> str:
	response = make_client("EMBEDDING").embeddings.create(
		model=os.environ["EMBEDDING_MODEL"],
		# Qwen3-Embedding puts an instruction before the query and nothing before documents.
		input=[
			f"Instruct: Given a question, retrieve the legal text that answers it\nQuery: {QUESTION}",
			RELATED,
			UNRELATED,
		],
		encoding_format="float",
	)
	question, related, unrelated = (item.embedding for item in response.data)
	return (
		f"{len(question)} dimensions, similarity to the question: "
		f"related text {cosine(question, related):.3f}, unrelated text {cosine(question, unrelated):.3f}"
	)


def cosine(a: list[float], b: list[float]) -> float:
	return sum(x * y for x, y in zip(a, b)) / (math.hypot(*a) * math.hypot(*b))


def run(prefix: str, check: Callable[[], str]) -> bool:
	"""Run one check, print its result and return whether it passed."""
	print(f"{prefix}: {os.environ[f'{prefix}_MODEL']}")
	start = time.perf_counter()
	try:
		result = check()
	except OpenAIError as error:
		# The response body holds the provider's own explanation, if there is one.
		print(f"  FAILED: {error} {getattr(error, 'body', None) or ''}")
		return False
	print(f"  OK in {time.perf_counter() - start:.1f} s: {result}")
	return True


def main() -> int:
	sys.stdout.reconfigure(encoding="utf-8")
	load_dotenv(Path(__file__).resolve().parent.parent / ".env")
	results = [run("LLM", try_llm), run("EMBEDDING", try_embedding)]
	return 0 if all(results) else 1


if __name__ == "__main__":
	sys.exit(main())
