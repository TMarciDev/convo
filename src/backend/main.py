"""The backend API: /health, and /ws, which streams the main graph's steps, sources and answer.
The same process serves the MCP server on its own port (see backend.mcp_server).

Run with: docker compose up backend
"""

import asyncio
import logging
import os
import time
import uuid
from contextlib import asynccontextmanager, contextmanager

import anyio.to_thread
import uvicorn

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
from phoenix.otel import register
from starlette.concurrency import iterate_in_threadpool

from backend.history import Message
from backend.mcp_server import mcp_app
from backend.stream import events
from shared.log import setup_logging

setup_logging()
logger = logging.getLogger(__name__)
MCP_PORT = 8001
RUNS_AT_ONCE = 50  # the thread pool that runs /ws and MCP questions; anyio's default is 40


class SecondServer(uvicorn.Server):
	"""A uvicorn server inside another one's event loop: it leaves the signals to the outer server, which stops it."""

	@contextmanager
	def capture_signals(self):
		yield


@asynccontextmanager
async def lifespan(app: FastAPI):
	anyio.to_thread.current_default_thread_limiter().total_tokens = RUNS_AT_ONCE  # set inside the event loop
	logger.info("Running at most %d questions at once", RUNS_AT_ONCE)
	logger.info("Tracing to Phoenix at %s", os.environ["PHOENIX_COLLECTOR_ENDPOINT"])
	register(project_name="backend", endpoint=os.environ["PHOENIX_COLLECTOR_ENDPOINT"], auto_instrument=True)
	logger.info("Starting the MCP server on port %d", MCP_PORT)
	mcp = SecondServer(uvicorn.Config(mcp_app(), host="0.0.0.0", port=MCP_PORT))
	task = asyncio.create_task(mcp.serve())
	logger.info("Backend ready")
	yield
	logger.info("Stopping the MCP server")
	mcp.should_exit = True
	await task


app = FastAPI(title="AI Act chatbot", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
	return {"status": "ok"}


@app.websocket("/ws")
async def ws(websocket: WebSocket) -> None:
	"""The client sends {"question": ...}, as many times as it likes. Each run goes to the thread pool,
	so several questions run at once, and its messages are sent as they come (see backend.stream.events).
	The connection is the conversation: each answered question and its final answer join its history,
	and its runs share one Phoenix session, which a new connection does not continue."""
	await websocket.accept()
	history: list[Message] = []
	session = str(uuid.uuid4())
	logger.info("Session %s: connected", session)
	try:
		while True:
			question = (await websocket.receive_json())["question"]
			logger.info("Session %s: question %d received: %s", session, len(history) // 2 + 1, question)
			began = time.perf_counter()
			async for event in iterate_in_threadpool(events(question, list(history), session)):
				await websocket.send_json(jsonable_encoder(event))
				if event["type"] == "answer":
					history += [Message(role="user", text=question), Message(role="assistant", text=event["answer"])]
					logger.info("Session %s: answer sent after %.1fs", session, time.perf_counter() - began)
				elif event["type"] == "error":
					logger.warning("Session %s: error sent after %.1fs: %s", session, time.perf_counter() - began, event["error"])
	except WebSocketDisconnect:
		logger.info("Session %s: disconnected after %d answered questions", session, len(history) // 2)
