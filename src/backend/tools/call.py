"""One tool call by name, as the research node and the MCP server make it."""

import logging
from typing import Any

from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool

from backend.records import ToolCall

logger = logging.getLogger(__name__)


def call_tool(tools: list[BaseTool], name: str, args: dict[str, Any], call_id: str | None, templates: dict) -> ToolCall:
	"""The call's record: the text the LLM gets and the artifact. A tool that fails on its input returns no artifact;
	an unknown tool gets the `unknown_tool` text and no artifact."""
	tool = next((tool for tool in tools if tool.name == name), None)
	if tool is None:
		logger.warning("Unknown tool: %s", name)
		return ToolCall(tool=name, args=args, content=templates["unknown_tool"].format(tool=name), artifact=None)
	message = tool.invoke({"type": "tool_call", "name": name, "args": args, "id": call_id})
	assert isinstance(message, ToolMessage)
	return ToolCall(tool=name, args=args, content=message.content, artifact=message.artifact)
