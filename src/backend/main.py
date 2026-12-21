"""The backend API: /health, and /ws, which streams the main graph's steps, sources and answer.
The same process serves the MCP server on its own port (see backend.mcp_server).

Run with: docker compose up backend
"""

import asyncio
import os
from contextlib import asynccontextmanager, contextmanager

import uvicorn

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
from phoenix.otel import register
from starlette.concurrency import iterate_in_threadpool

from backend.mcp_server import mcp_app
from backend.stream import events

MCP_PORT = 8001


class SecondServer(uvicorn.Server):
	"""A uvicorn server inside another one's event loop: it leaves the signals to the outer server, which stops it."""

	@contextmanager
	def capture_signals(self):
		yield


@asynccontextmanager
async def lifespan(app: FastAPI):
	register(project_name="backend", endpoint=os.environ["PHOENIX_COLLECTOR_ENDPOINT"], auto_instrument=True)
	mcp = SecondServer(uvicorn.Config(mcp_app(), host="0.0.0.0", port=MCP_PORT))
	task = asyncio.create_task(mcp.serve())
	yield
	mcp.should_exit = True
	await task


app = FastAPI(title="AI Act chatbot", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
	return {"status": "ok"}


@app.websocket("/ws")
async def ws(websocket: WebSocket) -> None:
	"""The client sends {"question": ...}, as many times as it likes. Each run goes to the thread pool,
	so several questions run at once, and its messages are sent as they come (see backend.stream.events)."""
	await websocket.accept()
	try:
		while True:
			question = (await websocket.receive_json())["question"]
			async for event in iterate_in_threadpool(events(question)):
				await websocket.send_json(jsonable_encoder(event))
	except WebSocketDisconnect:
		pass
