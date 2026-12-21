"""One chat: its websocket connection to the backend, its messages, and the thread that reads the replies into them.

The thread, not the Streamlit script, reads the connection, so an answer keeps arriving while the user looks at
another chat or the script reruns. The script only reads a chat's messages. See the backend's /ws for the messages.
"""

import json
import logging
import os
import threading
import time
from dataclasses import dataclass, field

from websockets.exceptions import ConnectionClosed
from websockets.sync.client import ClientConnection, connect

BACKEND_WS = os.environ.get("BACKEND_WS", "ws://localhost:8000/ws")
logger = logging.getLogger(__name__)


@dataclass
class Turn:
	"""One answer as it arrives: the finished steps, the sources, the streamed markdown, and at the end the whole result or an error."""

	steps: list[dict] = field(default_factory=list)  # the `node` messages: {"node", "output"}
	sources: list[dict] = field(default_factory=list)  # the retrieved articles, merged (backend.sources)
	text: str = ""
	result: dict | None = None  # the `answer` message: the graph's whole output
	error: str | None = None
	began: float = field(default_factory=time.perf_counter)

	@property
	def done(self) -> bool:
		return self.result is not None or self.error is not None


@dataclass
class Question:
	text: str


@dataclass
class Chat:
	"""The backend keeps the conversation per connection, so a chat keeps one connection for all its questions.
	One question at a time: the backend's replies carry no question id."""

	messages: list[Question | Turn] = field(default_factory=list)
	connection: ClientConnection | None = None

	@property
	def busy(self) -> bool:
		return bool(self.messages) and isinstance(self.messages[-1], Turn) and not self.messages[-1].done

	def ask(self, question: str) -> None:
		"""Sends the question; its answer arrives in the last message, a Turn."""
		assert not self.busy
		turn = Turn()
		self.messages += [Question(question), turn]
		logger.info("Sending question %d: %s", len(self.messages) // 2, question)
		try:
			self.connect().send(json.dumps({"question": question}))
		except (OSError, ConnectionClosed) as error:
			logger.error("The backend is not reachable at %s: %s", BACKEND_WS, error)
			turn.error = f"A backend nem érhető el: {error}"

	def connect(self) -> ClientConnection:
		"""The open connection, or a new one with its reader thread. A new connection starts a new conversation in the backend."""
		if self.connection is None:
			logger.info("Connecting to %s", BACKEND_WS)
			self.connection = connect(BACKEND_WS, max_size=None)
			threading.Thread(target=self.read, args=(self.connection,), daemon=True).start()
		return self.connection

	def read(self, connection: ClientConnection) -> None:
		"""Applies each message to the pending turn until the connection closes."""
		try:
			for message in connection:
				self.apply(json.loads(message))
		except ConnectionClosed:
			pass
		finally:
			logger.info("Connection to the backend closed")
			self.connection = None
			if self.busy:
				turn = self.messages[-1]
				assert isinstance(turn, Turn)
				logger.warning("The connection closed before the answer")
				turn.error = "Megszakadt a kapcsolat a backenddel."

	def apply(self, event: dict) -> None:
		turn = self.messages[-1] if self.busy else None
		if not isinstance(turn, Turn):
			return
		elapsed = time.perf_counter() - turn.began
		match event["type"]:
			case "node":
				turn.steps.append(event)
				logger.info("Step %d: %s [%.1fs]", len(turn.steps), event["node"], elapsed)
			case "sources":
				turn.sources = event["sources"]
				logger.info("%d source articles [%.1fs]", len(event["sources"]), elapsed)
			case "token":
				turn.text += event["text"]
			case "retry":  # the citation check rejected the draft; a new one streams
				turn.text = ""
				logger.info("The citation check rejected the draft; a new one streams [%.1fs]", elapsed)
			case "answer":
				turn.text = event["answer"]
				turn.result = event
				logger.info("Answer received: %d characters [%.1fs]", len(event["answer"]), elapsed)
			case "error":
				turn.error = event["error"]
				logger.error("The backend failed: %s [%.1fs]", event["error"], elapsed)
