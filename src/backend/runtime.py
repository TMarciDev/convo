"""What one question's run uses, built from the serving config: the LLM and the tools over the served run.

The API (backend.stream) and the MCP server call `runtime.resources`, so tests replace it with fakes in one place.
"""

from backend.config import ServingConfig
from backend.graph.state import GraphResources
from backend.tools.calculate_max_fine import fine_tool
from backend.tools.search_ai_act import rag_resources, search_tool
from shared import paths
from shared.chroma import chroma_client
from shared.models import chat_model
from shared.toolbox_schema.load import reviewed_entries


def resources(config: ServingConfig) -> GraphResources:
	"""The configured LLM, search_ai_act, and the fine calculator if the run has reviewed entries for it."""
	tools = [search_tool(rag_resources(config, chroma_client()), config.settings)]
	fine_entries = reviewed_entries(paths.RUNS_DIR / config.run / "toolbox.yaml").get("fine_calculator")
	if fine_entries:
		tools.append(fine_tool(fine_entries, config.settings))
	return GraphResources(llm=chat_model(config.settings["llm"]), tools=tools, settings=config.settings)
