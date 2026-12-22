"""Download EUR-Lex HTML documents by CELEX number and language."""

import argparse
import json
import logging
import re
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from shared.log import Progress, setup_logging

logger = logging.getLogger(__name__)

DATA_DIR = Path("data/sources")  # relative to the repository root, or /app in the container
SPARQL_URL = "https://publications.europa.eu/webapi/rdf/sparql?"


def resolve_celex(celex: str) -> str:
	"""The act's CELLAR document URL, from the publications office's SPARQL endpoint."""
	query = (
		"SELECT DISTINCT ?work WHERE { ?work "
		"<http://publications.europa.eu/ontology/cdm#work_id_document> "
		f'"celex:{celex}"^^<http://www.w3.org/2001/XMLSchema#string> '
		"} LIMIT 2"
	)
	logger.info("Resolving %s in CELLAR", celex)
	url = SPARQL_URL + urlencode({"query": query, "format": "application/sparql-results+json"})
	with urlopen(url, timeout=30) as response:
		results = json.load(response)["results"]["bindings"]
	if len(results) != 1:
		raise ValueError(f"expected one CELLAR document for {celex}, found {len(results)}")
	work = results[0]["work"]["value"]
	if not work.startswith("http://publications.europa.eu/resource/cellar/"):
		raise ValueError("unexpected CELLAR document URL")
	return work.replace("http://", "https://", 1)


def celex_number(value: str) -> str:
	if not re.fullmatch(r"[A-Za-z0-9()\-]+", value):
		raise argparse.ArgumentTypeError("invalid CELEX number: " + value)
	return value.upper()


def language_code(value: str) -> str:
	if not re.fullmatch(r"[A-Za-z]{2}", value):
		raise argparse.ArgumentTypeError("language must be a two-letter code: " + value)
	return value.upper()


def source_path(celex: str, language: str) -> Path:
	return DATA_DIR / f"{celex}_{language}.html"


def fetch(celex: str, language: str) -> Path:
	"""Return the act's file in DATA_DIR, downloading it first if it is not there.

	Raises OSError or ValueError if it cannot be downloaded.
	"""
	destination = source_path(celex, language)
	if destination.exists():
		logger.info("Using %s, already downloaded", destination)
	else:
		logger.info("%s is not there, downloading %s (%s)", destination, celex, language)
		download(resolve_celex(celex), language, destination)
	return destination


def download(url: str, language: str, destination: Path) -> None:
	logger.info("Downloading %s (%s)", url, language)
	request = Request(url, headers={
		"User-Agent": "EUR-Lex downloader/1.0",
		"Accept": "application/xhtml+xml",
		"Accept-Language": language.lower(),
	})
	with urlopen(request, timeout=30) as response:
		if response.status != 200:
			raise OSError(f"unexpected HTTP status {response.status}")
		if response.headers.get_content_type() not in ("application/xhtml+xml", "text/html"):
			raise OSError("response is not HTML")
		content = response.read()
	if not content:
		raise OSError("empty response")
	destination.parent.mkdir(parents=True, exist_ok=True)
	destination.write_bytes(content)
	logger.info("Downloaded %s -> %s (%d bytes)", url, destination, len(content))


def main(argv: list[str] | None = None) -> int:
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("celex", nargs="+", type=celex_number, help="one or more CELEX numbers")
	parser.add_argument(
		"-l", "--languages", nargs="+", required=True, type=language_code,
		help="one or more two-letter language codes, e.g. HU EN",
	)
	args = parser.parse_args(argv)
	setup_logging()

	progress = Progress(__name__, "Downloads")
	progress.start(len(args.celex) * len(args.languages))
	failed = False
	for celex in args.celex:
		try:
			url = resolve_celex(celex)
		except (OSError, URLError, ValueError, KeyError) as error:
			logger.error("Failed to resolve %s: %s", celex, error)
			failed = True
			progress.advance(f"{celex} failed", count=len(args.languages))
			continue
		for language in args.languages:
			try:
				download(url, language, source_path(celex, language))
				progress.advance(f"{celex} ({language})")
			except (OSError, URLError) as error:
				logger.error("Failed %s (%s): %s", celex, language, error)
				failed = True
				progress.advance(f"{celex} ({language}) failed")

	return 1 if failed else 0


if __name__ == "__main__":
	sys.exit(main())
