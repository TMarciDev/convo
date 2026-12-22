"""Wire the main graph: analyse → refuse, or (decompose →) research per sub-question → answer ⇄ check."""

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from backend.graph.nodes.analyse import analyse
from backend.graph.nodes.answer import answer
from backend.graph.nodes.check import check, route
from backend.graph.nodes.decompose import decompose
from backend.graph.nodes.refuse import refuse
from backend.graph.nodes.research import research
from backend.graph.state import GraphInput, GraphOutput, GraphResources, GraphState


def send_research(state: GraphState) -> list[Send]:
	"""One research node per sub-question, in parallel."""
	return [Send("research", {"question": question}) for question in state["sub_questions"]]


def after_analyse(state: GraphState) -> str | list[Send]:
	if state["route"] == "out_of_scope":
		return "refuse"
	if state["route"] == "multi_part":
		return "decompose"
	return send_research(state)


def build_graph():
	graph = StateGraph(GraphState, context_schema=GraphResources, input_schema=GraphInput, output_schema=GraphOutput)
	graph.add_node("analyse", analyse)
	graph.add_node("refuse", refuse)
	graph.add_node("decompose", decompose)
	graph.add_node("research", research)
	graph.add_node("answer", answer)
	graph.add_node("check", check)
	graph.add_edge(START, "analyse")
	graph.add_conditional_edges("analyse", after_analyse, ["refuse", "decompose", "research"])
	graph.add_edge("refuse", END)
	graph.add_conditional_edges("decompose", send_research, ["research"])
	graph.add_edge("research", "answer")
	graph.add_edge("answer", "check")
	graph.add_conditional_edges("check", route, {"answer": "answer", "done": END})
	return graph.compile()
