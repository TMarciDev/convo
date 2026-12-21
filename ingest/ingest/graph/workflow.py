"""Wire the ingest graph: fetch → parse → analyse and chunk (one each per article, in parallel) → embed → archive."""

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from ingest.graph.nodes.analyse import analyse
from ingest.graph.nodes.archive import archive
from ingest.graph.nodes.chunk import chunk
from ingest.graph.nodes.embed import embed
from ingest.graph.nodes.fetch import fetch
from ingest.graph.nodes.parse import parse
from ingest.graph.state import IngestInput, IngestState, Resources


def send_articles(state: IngestState) -> list[Send]:
	"""One analyse node and one chunk node per article."""
	settings = state["settings"]
	celex = settings["chunking"]["celex"]
	act_title = state["title"].short
	sends = []
	for article in state["articles"]:
		sends.append(Send("analyse", {
			"celex": celex, "act_title": act_title, "analysis": settings["analysis"], "article": article,
		}))
		sends.append(Send("chunk", {
			"celex": celex, "act_title": act_title, "limit": settings["chunking"]["limit"], "article": article,
		}))
	return sends


def build_graph():
	graph = StateGraph(IngestState, context_schema=Resources, input_schema=IngestInput)
	graph.add_node("fetch", fetch)
	graph.add_node("parse", parse)
	graph.add_node("analyse", analyse)
	graph.add_node("chunk", chunk)
	graph.add_node("embed", embed)
	graph.add_node("archive", archive)
	graph.add_edge(START, "fetch")
	graph.add_edge("fetch", "parse")
	graph.add_conditional_edges("parse", send_articles, ["analyse", "chunk"])
	graph.add_edge(["analyse", "chunk"], "embed")
	graph.add_edge("embed", "archive")
	graph.add_edge("archive", END)
	return graph.compile()
