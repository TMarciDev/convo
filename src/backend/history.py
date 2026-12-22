"""The conversation history: the visible messages of one websocket connection, as the LLM prompts get them."""

from typing import Literal, TypedDict


class Message(TypedDict):
	role: Literal["user", "assistant"]
	text: str


def recent(messages: list[Message], limits: dict) -> list[Message]:
	"""The newest messages, at most `max_messages` and `max_chars` in all, oldest first.
	The message that crosses the character limit is cut to what is left, and none before it is kept."""
	kept: list[Message] = []
	left = limits["max_chars"]
	for message in reversed(messages[-limits["max_messages"]:] if limits["max_messages"] else []):
		if left <= 0:
			break
		text = message["text"] if len(message["text"]) <= left else message["text"][:left] + "…"
		kept.append({"role": message["role"], "text": text})
		left -= len(message["text"])
	return kept[::-1]


def format_history(history: list[Message], templates: dict) -> str:
	"""The history for a prompt, one message per template; `no_history` if it is empty."""
	if not history:
		return templates["no_history"]
	return "\n\n".join(templates[f"history_{message['role']}"].format(text=message["text"]) for message in history)
