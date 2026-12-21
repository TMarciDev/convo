"""The calculate_max_fine tool: the fine_calculator kind's max_fine over the served run's reviewed entries."""

import json
import logging
from typing import Any, Literal

from langchain_core.tools import BaseTool, StructuredTool

from backend.tools.arguments import arguments
from shared.toolbox_schema.kinds.fine_calculator import CompanySize, FineCalculator, max_fine

logger = logging.getLogger(__name__)


def fine_tool(entries: list[dict], settings: dict) -> BaseTool:
	"""calculate_max_fine over the reviewed fine_calculator entries: the LLM picks the inputs, max_fine does the arithmetic.
	Its texts are the serving config's `tools.calculate_max_fine`."""
	texts = settings["tools"]["calculate_max_fine"]
	tiers = [(entry["article"], tier) for entry in entries for tier in FineCalculator.model_validate(entry["data"]).tiers]
	listing = "\n".join(
		texts["tier"].format(id=tier.id, description=tier.description, article=article, source=tier.source) for article, tier in tiers
	)
	tier_ids: Any = Literal[tuple(tier.id for _, tier in tiers)]  # the choices the LLM sees
	inputs = arguments("FineInputs", {
		"tier_id": (tier_ids, ...),
		"company_size": (CompanySize | None, None),
		"turnover_eur": (float | None, None),
	}, texts)

	def calculate(tier_id: str, company_size: CompanySize | None = None, turnover_eur: float | None = None) -> tuple[str, dict]:
		logger.info("calculate_max_fine: tier %s, company size %s, turnover %s EUR", tier_id, company_size, turnover_eur)
		result = max_fine(entries, tier_id, company_size, turnover_eur, texts)
		logger.info("calculate_max_fine: %s", result)
		return json.dumps(result, ensure_ascii=False), result

	return StructuredTool.from_function(
		calculate,
		name="calculate_max_fine",
		description=texts["description"].format(tiers=listing),
		args_schema=inputs,
		response_format="content_and_artifact",
		handle_validation_error=lambda error: settings["templates"]["invalid_input"].format(error=error),  # e.g. an unknown tier
	)
