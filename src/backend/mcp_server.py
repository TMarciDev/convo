"""The MCP server: the research LLM's tools (search_ai_act, calculate_max_fine) and ask, which runs the whole graph.

Served by the backend process on its own port (see backend.main), at http://localhost:8001/mcp. Every request reads
the active serving config again, as /ws does, so the tools, their descriptions and their arguments are the ones the
graph uses at that moment: this file has no texts of its own.
"""

import logging
import time
from typing import Any

import anyio
from fastapi.encoders import jsonable_encoder
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool
from langchain_core.utils.function_calling import convert_to_openai_tool
from mcp.server.lowlevel import Server
from mcp.types import CallToolRequestParams, CallToolResult, ListToolsResult, PaginatedRequestParams, TextContent, Tool
from pydantic import ValidationError

from backend import stream
from backend.config import ServingConfig, load_config
from backend.tools.arguments import arguments

MCP_SESSION = "mcp"  # every ask call, in one Phoenix session: ask has no history
logger = logging.getLogger(__name__)


def result(text: str, structured: Any = None, error: bool = False) -> CallToolResult:
	return CallToolResult(content=[TextContent(type="text", text=text)], structured_content=jsonable_encoder(structured), is_error=error)


def graph_tools(config: ServingConfig) -> dict[str, BaseTool]:
	"""The tools the research node has under this serving config."""
	return {tool.name: tool for tool in stream.resources(config).tools}


def ask_inputs(settings: dict):
	return arguments("AskInputs", {"question": (str, ...)}, settings["tools"]["ask"])


def list_tools() -> list[Tool]:
	"""The graph's tools as the LLM sees them, and ask."""
	config = load_config()
	tools = []
	for tool in graph_tools(config).values():
		function = convert_to_openai_tool(tool)["function"]
		tools.append(Tool(name=function["name"], description=function.get("description"), input_schema=function["parameters"]))
	ask = config.settings["tools"]["ask"]
	tools.append(Tool(name="ask", description=ask["description"], input_schema=ask_inputs(config.settings).model_json_schema()))
	logger.info("MCP: listed %d tools: %s", len(tools), ", ".join(tool.name for tool in tools))
	return tools


def run_tool(name: str, args: dict) -> CallToolResult:
	"""A graph tool: the text the LLM would get, and its artifact (the articles and chunks, or the calculation)."""
	logger.info("MCP: calling %s with %s", name, args)
	config = load_config()
	settings = config.settings
	if name == "ask":
		try:
			return ask(ask_inputs(settings).model_validate(args).model_dump()["question"])
		except ValidationError as error:
			logger.warning("MCP: invalid input for ask: %s", error)
			return result(settings["templates"]["invalid_input"].format(error=error), error=True)
	tools = graph_tools(config)
	if name not in tools:
		logger.warning("MCP: unknown tool %s", name)
		return result(settings["templates"]["unknown_tool"].format(tool=name), error=True)
	message = tools[name].invoke({"type": "tool_call", "name": name, "args": args, "id": "mcp"})
	assert isinstance(message, ToolMessage)
	logger.info("MCP: %s returned %d characters%s", name, len(str(message.content)), "" if message.artifact is not None else ", as an error")
	return result(str(message.content), message.artifact, error=message.artifact is None)


def ask(question: str) -> CallToolResult:
	"""Runs the graph as /ws does. The text is the answer; the structured content is the graph's output, the sources,
	and the steps, each node with its output and the seconds since the start."""
	start = time.perf_counter()
	steps: list[dict] = []
	sources: list[dict] = []
	for event in stream.events(question, session=MCP_SESSION):
		if event["type"] == "node":
			steps.append({"node": event["node"], "seconds": round(time.perf_counter() - start, 3), "output": event["output"]})
		elif event["type"] == "sources":
			sources = event["sources"]
		elif event["type"] == "error":
			logger.warning("MCP: ask failed after %.1fs: %s", time.perf_counter() - start, event["error"])
			return result(event["error"], {"error": event["error"], "steps": steps}, error=True)
		elif event["type"] == "answer":
			logger.info("MCP: ask answered in %.1fs", time.perf_counter() - start)
			answer = {key: value for key, value in event.items() if key != "type"}
			return result(answer["answer"], {**answer, "sources": sources, "steps": steps})
	raise RuntimeError("the run ended without an answer")


async def on_list_tools(context, params: PaginatedRequestParams | None) -> ListToolsResult:
	return ListToolsResult(tools=await anyio.to_thread.run_sync(list_tools))


async def on_call_tool(context, params: CallToolRequestParams) -> CallToolResult:
	return await anyio.to_thread.run_sync(run_tool, params.name, params.arguments or {})  # blocking, as /ws runs in the thread pool


server = Server("ai-act", on_list_tools=on_list_tools, on_call_tool=on_call_tool)


def mcp_app():
	"""The Starlette app: one JSON response per request, no sessions. host 0.0.0.0, so other containers may call it."""
	return server.streamable_http_app(json_response=True, stateless_http=True, host="0.0.0.0")
