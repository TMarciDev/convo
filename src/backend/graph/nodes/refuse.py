from langgraph.runtime import Runtime

from backend.graph.state import GraphState, Resources


def refuse(state: GraphState, runtime: Runtime[Resources]) -> dict:
	"""The out-of-scope reply, from the serving config's template."""
	return {"answer": runtime.context.settings["templates"]["refuse"]}
