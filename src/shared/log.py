"""Logging for the code that runs in Docker: one format, the level from LOG_LEVEL, and a progress counter."""

import logging
import os
import threading
import time

FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"
QUIET = ("httpx", "httpcore", "openai", "urllib3")  # they log every request at INFO


def setup_logging() -> None:
	"""Log to stderr at LOG_LEVEL (INFO by default); the HTTP clients only their warnings. Calling it again does nothing."""
	logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO").upper(), format=FORMAT, datefmt="%H:%M:%S")
	for name in QUIET:
		logging.getLogger(name).setLevel(logging.WARNING)


class Progress:
	"""Counts the finished items of a task, from any thread, and logs each with the percentage done, the elapsed time and
	an estimate of the time left."""

	def __init__(self, logger: str, task: str):
		self.logger = logging.getLogger(logger)
		self.task = task
		self.total = self.done = 0
		self.began = time.perf_counter()
		self._lock = threading.Lock()

	def start(self, total: int) -> None:
		with self._lock:
			self.total, self.done, self.began = total, 0, time.perf_counter()
		self.logger.info("%s: started, %d to do", self.task, total)

	def advance(self, item: str = "", count: int = 1) -> None:
		with self._lock:
			self.done += count
			done, total = self.done, self.total
		elapsed = time.perf_counter() - self.began
		percent = 100 * done / total if total else 100.0
		left = elapsed / done * (total - done) if done and total > done else 0.0
		self.logger.info(
			"%s: %d/%d (%.0f%%) %s [%.1fs elapsed, ~%.0fs left]", self.task, done, total, percent, item, elapsed, left
		)
