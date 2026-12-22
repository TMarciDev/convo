"""Wire the ingest graph: fetch → parse → analysis and chunk (one each per article, in parallel) → embed → archive.

An article's analysis is a subgraph: analyse → validate, back to analyse with the error on a mismatch.
"""

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from ingest.graph.nodes.analyse import analyse
from ingest.graph.nodes.archive import archive
from ingest.graph.nodes.chunk import chunk
from ingest.graph.nodes.embed import embed
from ingest.graph.nodes.fetch import fetch
from ingest.graph.nodes.parse import parse
from ingest.graph.nodes.validate import route, validate
from ingest.graph.state import AnalysisInput, AnalysisOutput, AnalysisState, IngestInput, IngestState, Resources


def send_articles(state: IngestState) -> list[Send]:
	"""One analysis and one chunk node per article."""
	settings = state["settings"]
	celex = settings["chunking"]["celex"]
	act_title = state["title"].short
	sends = []
	for article in state["articles"]:
		sends.append(Send("analysis", {
			"celex": celex, "act_title": act_title, "analysis": settings["analysis"], "article": article,
		}))
		sends.append(Send("chunk", {
			"celex": celex, "act_title": act_title, "limit": settings["chunking"]["limit"], "article": article,
		}))
	return sends


def build_analysis():
	graph = StateGraph(AnalysisState, context_schema=Resources, input_schema=AnalysisInput, output_schema=AnalysisOutput)
	graph.add_node("analyse", analyse)
	graph.add_node("validate", validate)
	graph.add_edge(START, "analyse")
	graph.add_edge("analyse", "validate")
	graph.add_conditional_edges("validate", route, {"analyse": "analyse", "done": END})
	return graph.compile()


def build_graph():
	graph = StateGraph(IngestState, context_schema=Resources, input_schema=IngestInput)
	graph.add_node("fetch", fetch)
	graph.add_node("parse", parse)
	graph.add_node("analysis", build_analysis())
	graph.add_node("chunk", chunk)
	graph.add_node("embed", embed)
	graph.add_node("archive", archive)
	graph.add_edge(START, "fetch")
	graph.add_edge("fetch", "parse")
	graph.add_conditional_edges("parse", send_articles, ["analysis", "chunk"])
	graph.add_edge(["analysis", "chunk"], "embed")
	graph.add_edge("embed", "archive")
	graph.add_edge("archive", END)
	return graph.compile()
