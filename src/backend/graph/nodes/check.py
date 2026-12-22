import logging
import re

from langgraph.runtime import Runtime

from backend.graph.prompts import article_list
from backend.graph.state import GraphResources, GraphState
from backend.records import CitationCheck, ResearchRecord, found_articles

logger = logging.getLogger(__name__)
# An article number before "cikk", also in a list: "5. cikk", "99. és a 101. cikk", "5., 6. vagy 7. cikkében".
CITATION = re.compile(r"\b(\d+[a-z]?)\.(?=(?:\s*(?:,|és|vagy|–|-)\s*(?:az?\s+)?\d+[a-z]?\.)*\s*cikk)")


def cited_articles(text: str) -> list[str]:
	"""The article numbers cited in the text, in order of first mention."""
	return list(dict.fromkeys(CITATION.findall(text)))


def retrieved_articles(research: list[ResearchRecord]) -> set[str]:
	"""The articles in the tool results: search_ai_act's articles and the sources a calculator cites."""
	articles = {article["article"] for article in found_articles(research)}
	for record in research:
		for call in record["calls"]:
			for source in (call["artifact"] or {}).get("sources", []):
				articles.update(cited_articles(source))
	return articles


def check(state: GraphState, runtime: Runtime[GraphResources]) -> dict:
	"""Every cited article must be in the tool results. If not, retry the answer; after the last retry, add a warning."""
	settings = runtime.context.settings
	previous = state.get("check")
	retries = previous["retries"] + 1 if previous else 0
	cited = cited_articles(state["answer"])
	retrieved = retrieved_articles(state.get("research", []))
	unsupported = [article for article in cited if article not in retrieved]
	retry = bool(unsupported) and retries < settings["citation_retries"]
	logger.info("Check %d: cited %s, unsupported %s -> %s", retries, cited or "none", unsupported or "none",
		"retry" if retry else ("warning added" if unsupported else "ok"))
	update: dict = {"check": CitationCheck(cited=cited, unsupported=unsupported, retries=retries, retry=retry)}
	if unsupported and not retry:
		warning = settings["templates"]["citation_warning"].format(articles=article_list(unsupported, settings["templates"]))
		update["answer"] = f"{state['answer']}\n\n{warning}"
	return update


def route(state: GraphState) -> str:
	return "answer" if state["check"]["retry"] else "done"
