"""Check an article's tool entries against its text: every paragraph an entry cites exists, and every number it extracted is in its paragraph."""

import logging
import re

from langgraph.runtime import Runtime

from ingest.chunking import Article
from ingest.graph.state import AnalysisState, Resources

# A number as the act writes it: 35 000 000 (with spaces, also non-breaking), 7, 7,5
NUMBER = re.compile(r"\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?:,\d+)?|\d+(?:,\d+)?")
LABEL = re.compile(r"\(?(\d+[a-z]?)\)?\s*$")
logger = logging.getLogger(__name__)


def numbers_in(text: str) -> set[float]:
	return {float(re.sub(r"[ \u00a0\u202f]", "", found).replace(",", ".")) for found in NUMBER.findall(text)}


def paragraph_label(cited: str) -> str:
	"""The paragraph's label as the parser writes it, from "(3)", "3" or "99. cikk (3)"."""
	match = LABEL.search(cited.strip())
	return f"({match.group(1)})" if match else cited.strip()


def mismatches(entry: dict, article: Article, runtime: Runtime[Resources]) -> list[str]:
	kind = runtime.context.kinds[entry["kind"]]
	data = kind.model_validate(entry["data"])
	paragraphs = {node.label: node.render() for node in article.nodes if node.label}
	errors = []
	for cited in dict.fromkeys(data.cited_paragraphs()):
		if paragraph_label(cited) not in paragraphs:
			errors.append(f"{entry['kind']}: the article has no paragraph {cited}; its paragraphs are {', '.join(paragraphs)}")
	for cited, number in data.cited_numbers():
		text = paragraphs.get(paragraph_label(cited))
		if text is not None and float(number) not in numbers_in(text):
			errors.append(f"{entry['kind']}: {number:g} is not in paragraph {cited}")
	return errors


def validate(state: AnalysisState, runtime: Runtime[Resources]) -> dict:
	"""Pass, send the error back to analyse while corrections are left, or stop the run."""
	article = state["article"]
	errors = [error for entry in state["tool_entries"] for error in mismatches(entry, article, runtime)]
	if not errors:
		runtime.context.analysed.advance(f"article {article.number}: {len(state['tool_entries'])} tool entries valid")
		return {"error": ""}
	error = "; ".join(errors)
	retries = state["analysis"]["validation_retries"]
	logger.warning("Article %s: the tool entries do not match the text (%d/%d corrections used): %s",
		article.number, state["corrections"], retries, error)
	if state["corrections"] >= retries:
		raise ValueError(
			f"Article {article.number}: the tool entries still do not match the text after {retries} corrections: {error}"
		)
	return {"error": error}


def route(state: AnalysisState) -> str:
	return "analyse" if state["error"] else "done"
