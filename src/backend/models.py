"""The models a serving config and its run call for."""

import logging
import os
from collections.abc import Callable
from functools import cache

from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from pydantic import SecretStr
from tokenizers import Tokenizer

logger = logging.getLogger(__name__)


def embeddings(embedding: dict) -> OpenAIEmbeddings:
	"""The run's embedding model (the ingest config's embedding section), so queries match the collection."""
	return OpenAIEmbeddings(
		model=embedding["model"],
		base_url=embedding["base_url"],
		api_key=SecretStr(os.environ["EMBEDDING_API_KEY"]),
		check_embedding_ctx_length=False,  # send text, not OpenAI token ids
	)


@cache
def _tokenizer(name: str) -> Tokenizer:
	logger.info("Loading the tokenizer %s", name)
	return Tokenizer.from_pretrained(name)  # downloaded once into HF_HOME


def token_counter(tokenizer: str) -> Callable[[str], int]:
	"""Counts tokens with the run's tokenizer, the one that measured its chunks."""
	loaded = _tokenizer(tokenizer)
	return lambda text: len(loaded.encode(text).ids)


def chat_model(llm: dict) -> ChatOpenAI:
	"""The serving config's LLM."""
	return ChatOpenAI(
		model=llm["model"],
		base_url=llm["base_url"],
		api_key=SecretStr(os.environ["LLM_API_KEY"]),
		temperature=llm["temperature"],
		max_retries=3,
	)
