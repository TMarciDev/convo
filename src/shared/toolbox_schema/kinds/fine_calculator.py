"""The fine_calculator kind: the maximum administrative fine, from the tiers an article sets.

The LLM extracts the tiers (schema); the arithmetic is code (max_fine). See docs/SPEC.md, "Tools".
"""

from typing import Literal

from pydantic import BaseModel, Field

from shared.toolbox_schema.kinds.base import ToolKind

Rule = Literal["higher", "lower"]
CompanySize = Literal["large", "sme", "small_mid_cap"]
COMPANY_SIZES: tuple[CompanySize, ...] = ("large", "sme", "small_mid_cap")


class Tier(BaseModel):
	"""One group of breaches with its own maximum fine. What each field means, the LLM reads in the ingest config."""

	id: str
	description: str
	source: str  # the paragraph that sets the two amounts, e.g. (3)
	cap_eur: int
	turnover_percent: float
	large: Rule
	sme: Rule
	small_mid_cap: Rule
	size_rule_sources: list[str] = Field(default_factory=list)  # the paragraphs that set a different rule for smaller companies
	note: str = ""  # added by a reviewer, if the LLM leaves it out


class FineCalculator(ToolKind):
	"""The tiers of maximum fines one article sets, each a fixed amount in EUR and a percentage of the annual turnover."""

	tiers: list[Tier]

	def cited_numbers(self) -> list[tuple[str, float]]:
		return [pair for tier in self.tiers for pair in ((tier.source, tier.cap_eur), (tier.source, tier.turnover_percent))]

	def cited_paragraphs(self) -> list[str]:
		return super().cited_paragraphs() + [source for tier in self.tiers for source in tier.size_rule_sources]


def find_tier(entries: list[dict], tier_id: str) -> tuple[str, Tier]:
	"""The tier with this id, and the article it comes from, among the fine_calculator entries."""
	ids = []
	for entry in entries:
		for tier in FineCalculator.model_validate(entry["data"]).tiers:
			if tier.id == tier_id:
				return entry["article"], tier
			ids.append(tier.id)
	raise ValueError(f"no fine tier {tier_id!r}; the tiers are {', '.join(ids)}")


def max_fine(
	entries: list[dict], tier_id: str, company_size: CompanySize | None, turnover_eur: float | None, texts: dict
) -> dict:
	"""The maximum fine for a breach tier and company size, and how it was worked out.

	`entries` are the reviewed fine_calculator entries ({"article", "data"}). Without a company size or a
	turnover there is no number: the result names the missing inputs instead (and without a size, no rule).
	`texts` are from the serving config: `source` formats a cited paragraph ({article}, {paragraph}), and
	`no_size_rule` is the note for a smaller company in a tier with no size rule of its own, e.g. Article 101,
	which Article 99's SME relief does not cover.
	"""
	article, tier = find_tier(entries, tier_id)

	def source(paragraph: str) -> str:
		return texts["source"].format(article=article, paragraph=paragraph)

	sources = [source(tier.source)]
	notes = [tier.note] if tier.note else []
	rule: Rule | None = None if company_size is None else getattr(tier, company_size)
	if company_size not in (None, "large"):
		sources += [source(paragraph) for paragraph in tier.size_rule_sources]
		if rule == "higher" and not tier.size_rule_sources:
			notes.append(texts["no_size_rule"])
	result: dict = {
		"tier": tier.id,
		"description": tier.description,
		"company_size": company_size,
		"rule": rule,
		"cap_eur": tier.cap_eur,
		"turnover_percent": tier.turnover_percent,
		"sources": sources,
		"notes": notes,
	}
	if company_size is None or turnover_eur is None:
		missing = [name for name, value in (("company_size", company_size), ("turnover_eur", turnover_eur)) if value is None]
		return {**result, "missing": missing}
	turnover_amount = turnover_eur * tier.turnover_percent / 100
	amount = max(tier.cap_eur, turnover_amount) if rule == "higher" else min(tier.cap_eur, turnover_amount)
	return {**result, "turnover_eur": turnover_eur, "turnover_amount_eur": turnover_amount, "max_fine_eur": amount}
