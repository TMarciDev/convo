"""Wire the RAG subgraph: embed → search → assemble."""

from langgraph.graph import END, START, StateGraph

from backend.rag.nodes.assemble import assemble
from backend.rag.nodes.embed import embed
from backend.rag.nodes.search import search
from backend.rag.state import RagInput, RagOutput, RagResources, RagState


def build_graph():
	graph = StateGraph(RagState, context_schema=RagResources, input_schema=RagInput, output_schema=RagOutput)
	graph.add_node("embed", embed)
	graph.add_node("search", search)
	graph.add_node("assemble", assemble)
	graph.add_edge(START, "embed")
	graph.add_edge("embed", "search")
	graph.add_edge("search", "assemble")
	graph.add_edge("assemble", END)
	return graph.compile()
