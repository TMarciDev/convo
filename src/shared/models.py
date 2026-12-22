"""The models a config calls for, built the same way in ingest and in the backend."""

import logging
import os
from collections.abc import Callable
from functools import cache

from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from pydantic import SecretStr
from tokenizers import Tokenizer

logger = logging.getLogger(__name__)


def embeddings(embedding: dict, batch_size: int = 1000) -> OpenAIEmbeddings:
	"""An ingest config's embedding model (its `embedding` section). `batch_size` texts go in one request."""
	return OpenAIEmbeddings(
		model=embedding["model"],
		base_url=embedding["base_url"],
		api_key=SecretStr(os.environ["EMBEDDING_API_KEY"]),
		check_embedding_ctx_length=False,  # send text, not OpenAI token ids
		chunk_size=batch_size,
	)


def chat_model(llm: dict, max_tokens: int | None = None) -> ChatOpenAI:
	"""A config's LLM: its model, base_url and temperature."""
	return ChatOpenAI(
		model=llm["model"],
		base_url=llm["base_url"],
		api_key=SecretStr(os.environ["LLM_API_KEY"]),
		temperature=llm["temperature"],
		max_completion_tokens=max_tokens,
		max_retries=3,
	)


@cache
def _tokenizer(name: str) -> Tokenizer:
	logger.info("Loading the tokenizer %s", name)
	return Tokenizer.from_pretrained(name)  # downloaded once into HF_HOME


def token_counter(tokenizer: str) -> Callable[[str], int]:
	"""Counts tokens with a run's tokenizer, the one that measures its chunks."""
	loaded = _tokenizer(tokenizer)
	return lambda text: len(loaded.encode(text).ids)
