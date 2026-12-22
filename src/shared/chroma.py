"""The Chroma server at CHROMA_HOST:CHROMA_PORT."""

import logging
import os
from functools import cache

import chromadb
from chromadb.api import ClientAPI

logger = logging.getLogger(__name__)


@cache
def chroma_client() -> ClientAPI:
	"""One client per process."""
	logger.info("Connecting to Chroma at %s:%s", os.environ["CHROMA_HOST"], os.environ["CHROMA_PORT"])
	return chromadb.HttpClient(host=os.environ["CHROMA_HOST"], port=int(os.environ["CHROMA_PORT"]))
