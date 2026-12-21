"""The fine calculator, on the tiers the AI Act sets (docs/SPEC.md, "Tools").

The hand-written entries below always run. The reviewed entries of the AI Act run are checked against the same
table once a person has reviewed them (set `reviewed: true` in its toolbox.yaml); until then that test is skipped.
"""

import tempfile
import unittest
from pathlib import Path

import yaml

from shared.toolbox_schema.kinds.fine_calculator import COMPANY_SIZES, FineCalculator, find_tier, max_fine
from shared.toolbox_schema.load import load_entries, reviewed_entries

REVIEWED_RUN = Path("data/runs/structural-512-mini-t/toolbox.yaml")  # relative to the repository root, or /app
NO_SIZE_RULE = "no size rule"
TEXTS = {"source": "{article}. cikk {paragraph}", "no_size_rule": NO_SIZE_RULE}  # as in the serving config

# (article, paragraph): fixed cap, % of turnover, the rule for large, SME and small mid-cap companies
SPEC = {
	("99", "(3)"): (35_000_000, 7, ("higher", "lower", "higher")),
	("99", "(4)"): (15_000_000, 3, ("higher", "lower", "lower")),
	("99", "(5)"): (7_500_000, 1, ("higher", "lower", "lower")),
	("101", "(1)"): (15_000_000, 3, ("higher", "higher", "higher")),
}


def tier(id: str, source: str, cap: int, percent: float, rules: tuple[str, str, str], size_sources=(), note=""):
	large, sme, small_mid_cap = rules
	return {
		"id": id, "description": id, "source": source, "cap_eur": cap, "turnover_percent": percent,
		"large": large, "sme": sme, "small_mid_cap": small_mid_cap, "size_rule_sources": list(size_sources), "note": note,
	}


ENTRIES = [
	{"kind": "fine_calculator", "article": "99", "reviewed": True, "data": {"tiers": [
		tier("prohibited_practice", "(3)", *SPEC[("99", "(3)")], size_sources=["(6)"]),
		tier("operator_obligations", "(4)", *SPEC[("99", "(4)")], size_sources=["(6)", "(6a)"]),
		tier("incorrect_information", "(5)", *SPEC[("99", "(5)")], size_sources=["(6)", "(6a)"]),
	]}},
	{"kind": "fine_calculator", "article": "101", "reviewed": True, "data": {"tiers": [
		tier("gpai_provider", "(1)", *SPEC[("101", "(1)")]),
	]}},
]


def expected(cap: int, percent: float, rule: str, turnover: float) -> float:
	amount = turnover * percent / 100
	return max(cap, amount) if rule == "higher" else min(cap, amount)


class Cases:
	"""A holder, so that the loader runs the shared cases only through the subclasses below."""

	class Calculator(unittest.TestCase):
		"""The cases, for any entries that hold the tiers in SPEC."""

		entries: list[dict]

		def tier_ids(self) -> dict[tuple[str, str], str]:
			ids = {}
			for entry in self.entries:
				for found in FineCalculator.model_validate(entry["data"]).tiers:
					ids[(entry["article"], found.source)] = found.id
			return ids

		def test_every_tier_is_there(self):
			self.assertEqual(set(self.tier_ids()), set(SPEC))

		def test_every_tier_and_company_size(self):
			ids = self.tier_ids()
			for key, (cap, percent, rules) in SPEC.items():
				for size, rule in zip(COMPANY_SIZES, rules):
					for turnover in (10_000_000, 100_000_000, 2_000_000_000, 50_000_000_000):
						with self.subTest(tier=key, size=size, turnover=turnover):
							result = max_fine(self.entries, ids[key], size, turnover, TEXTS)
							self.assertEqual(result["rule"], rule)
							self.assertAlmostEqual(result["max_fine_eur"], expected(cap, percent, rule, turnover))
							self.assertEqual(result["sources"][0], f"{key[0]}. cikk {key[1]}")

		def test_where_the_two_caps_cross(self):
			ids = self.tier_ids()
			for key, (cap, percent, _) in SPEC.items():
				crossing = cap * 100 / percent  # e.g. 500 million EUR for 35 million and 7%
				for size in COMPANY_SIZES:
					with self.subTest(tier=key, size=size):
						below = max_fine(self.entries, ids[key], size, crossing - 1_000_000, TEXTS)["max_fine_eur"]
						at = max_fine(self.entries, ids[key], size, crossing, TEXTS)["max_fine_eur"]
						above = max_fine(self.entries, ids[key], size, crossing + 1_000_000, TEXTS)["max_fine_eur"]
						self.assertAlmostEqual(at, cap)
						if max_fine(self.entries, ids[key], size, crossing, TEXTS)["rule"] == "higher":
							self.assertAlmostEqual(below, cap)
							self.assertGreater(above, cap)
						else:
							self.assertLess(below, cap)
							self.assertAlmostEqual(above, cap)

		def test_smaller_companies_are_told_when_no_size_rule_applies(self):
			ids = self.tier_ids()
			for key in SPEC:
				for size in COMPANY_SIZES:
					with self.subTest(tier=key, size=size):
						notes = max_fine(self.entries, ids[key], size, 1e9, TEXTS)["notes"]
						self.assertEqual(NO_SIZE_RULE in notes, key[0] == "101" and size != "large")

		def test_a_missing_turnover_is_named_instead_of_a_number(self):
			for key, tier_id in self.tier_ids().items():
				for size in COMPANY_SIZES:
					with self.subTest(tier=key, size=size):
						result = max_fine(self.entries, tier_id, size, None, TEXTS)
						self.assertEqual(result["missing"], ["turnover_eur"])
						self.assertNotIn("max_fine_eur", result)

		def test_a_missing_company_size_is_named_and_gives_no_rule(self):
			for key, tier_id in self.tier_ids().items():
				with self.subTest(tier=key):
					result = max_fine(self.entries, tier_id, None, 1e9, TEXTS)
					self.assertEqual((result["missing"], result["rule"]), (["company_size"], None))
					self.assertEqual(result["sources"], [f"{key[0]}. cikk {key[1]}"])
					self.assertNotIn("max_fine_eur", result)
					self.assertEqual(max_fine(self.entries, tier_id, None, None, TEXTS)["missing"], ["company_size", "turnover_eur"])


class HandWrittenEntriesTest(Cases.Calculator):
	entries = ENTRIES

	def test_size_rule_sources_only_for_smaller_companies(self):
		self.assertEqual(max_fine(self.entries, "operator_obligations", "large", 1e9, TEXTS)["sources"], ["99. cikk (4)"])
		self.assertEqual(
			max_fine(self.entries, "operator_obligations", "small_mid_cap", 1e9, TEXTS)["sources"],
			["99. cikk (4)", "99. cikk (6)", "99. cikk (6a)"],
		)

	def test_article_101_keeps_the_higher_amount_with_a_note(self):
		result = max_fine(self.entries, "gpai_provider", "sme", 100_000_000, TEXTS)
		self.assertEqual((result["rule"], result["max_fine_eur"]), ("higher", 15_000_000))
		self.assertEqual(result["notes"], [NO_SIZE_RULE])

	def test_a_reviewers_note_comes_first(self):
		entries = [{"article": "101", "data": {"tiers": [tier("gpai_provider", "(1)", *SPEC[("101", "(1)")], note="Lásd még.")]}}]
		self.assertEqual(max_fine(entries, "gpai_provider", "sme", 1e9, TEXTS)["notes"], ["Lásd még.", NO_SIZE_RULE])
		self.assertEqual(max_fine(entries, "gpai_provider", "large", 1e9, TEXTS)["notes"], ["Lásd még."])

	def test_an_unknown_tier(self):
		with self.assertRaisesRegex(ValueError, "prohibited_practice"):
			find_tier(self.entries, "nope")


@unittest.skipUnless(
	REVIEWED_RUN.exists() and load_entries(REVIEWED_RUN)
	and all(entry.get("reviewed") is True for entry in load_entries(REVIEWED_RUN)),
	f"{REVIEWED_RUN} is missing or not reviewed",
)
class ReviewedEntriesTest(Cases.Calculator):
	"""The AI Act run's entries, after review."""

	def setUp(self):
		self.entries = reviewed_entries(REVIEWED_RUN)["fine_calculator"]


class LoadTest(unittest.TestCase):
	def test_only_reviewed_entries_by_kind(self):
		with tempfile.TemporaryDirectory() as folder:
			path = Path(folder) / "toolbox.yaml"
			path.write_text(yaml.safe_dump([ENTRIES[0], {**ENTRIES[1], "reviewed": False}]), encoding="utf-8")
			self.assertEqual(reviewed_entries(path), {"fine_calculator": [ENTRIES[0]]})
			self.assertEqual(len(load_entries(path)), 2)
		self.assertEqual(load_entries(Path(folder) / "missing.yaml"), [])


if __name__ == "__main__":
	unittest.main()
