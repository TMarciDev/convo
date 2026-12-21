"""What every tool kind's schema provides, so that ingest can check an entry against its article."""

from pydantic import BaseModel


class ToolKind(BaseModel):
	"""The data the LLM extracts from one article for one kind. What it is for, the LLM reads in the ingest config (analysis.schema)."""

	def cited_numbers(self) -> list[tuple[str, float]]:
		"""Each extracted number, with the paragraph that must contain it, e.g. ("(3)", 35000000)."""
		raise NotImplementedError

	def cited_paragraphs(self) -> list[str]:
		"""Every paragraph the entry cites; each must exist in the article."""
		return [paragraph for paragraph, _ in self.cited_numbers()]
