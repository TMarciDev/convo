"""Run from the repository root with: python -m unittest discover -s ingest/tests -t ingest"""

import re
import tempfile
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

from ingest.chunking import Article, chunk_article, load_articles, load_title
from ingest.download import DATA_DIR

AI_ACT = DATA_DIR / "02024R1689-20260727_HU.html"
GDPR = DATA_DIR / "02016R0679-20160504_HU.html"
DSA = DATA_DIR / "02022R2065-20221027_HU.html"

POINT = (
	'<div class="grid-container grid-list"><div class="list grid-list-column-1"><span>{}</span></div>'
	'<div class="grid-list-column-2"><p class="norm">{}</p></div></div>'
)
SAMPLE = f"""
<div id="cpt_I"><p class="title-division-1">I. FEJEZET</p><p class="title-division-2">RENDELKEZÉSEK</p>
<div class="eli-subdivision" id="art_4a">
	<p class="title-article-norm">4a. cikk</p>
	<div class="eli-title"><p class="stitle-article-norm">Minta</p></div>
	<div class="norm"><span class="no-parag">(1) </span><div class="norm inline-element">
		<p class="norm inline-element">Tilos:</p>{POINT.format("a) ", "első pont;")}{POINT.format("b) ", "második pont.")}
	</div></div>
	<p class="norm">Második albekezdés.</p>
	<p class="modref"><a href="x">▼M1</a></p>
	<div class="norm"><span class="no-parag">(2) </span><div class="norm inline-element">A rendelet
		(<a href="#E0001"><span class="superscript">1</span></a>) szerint 10<span class="superscript">25</span>.</div></div>
</div></div>
"""


# A numbered point set as a table (GDPR), and a dash point whose text is a div.list (GDPR, DSA).
TABLE = (
	'<table><col width="5%"/><col width="95%"/><tr><td><p class="dlist-term">{}</p></td>'
	"<td>{}</td></tr></table>"
)
DASH = (
	'<div class="grid-container grid-list"><div class="list grid-list-column-1"><span>— </span></div>'
	'<div class="grid-list-column-2"><div class="list">{}</div></div></div>'
)
OLDER_SAMPLE = f"""
<div class="eli-subdivision" id="art_4">
	<p class="title-article-norm">4. cikk</p>
	<div class="eli-title"><p class="stitle-article-norm">Fogalmak</p></div>
	<p class="norm">E rendelet alkalmazásában:</p>
	{TABLE.format("1.", '<p class="dlist-definition">„adat” : bármely információ;</p>')}
	{TABLE.format("2.", '<p class="normal">„központ” : </p>' + POINT.format("a) ", "a hely;"))}
	<div class="norm"><span class="no-parag">(2) </span><div class="norm inline-element">
		<p class="norm inline-element">Kinevezi:</p>{DASH.format("a parlament;")}{DASH.format("a kormány.")}
	</div></div>
</div>
"""


def load_sample(sample=SAMPLE):
	with tempfile.TemporaryDirectory() as folder:
		path = Path(folder) / "sample.html"
		path.write_text(f'<html><head><meta charset="utf-8"/></head><body>{sample}</body></html>', encoding="utf-8")
		return load_articles(path)[0]


class SampleTest(unittest.TestCase):
	def setUp(self):
		self.article = load_sample()

	def test_article_text(self):
		self.assertEqual(self.article.divisions, ["I. FEJEZET – RENDELKEZÉSEK"])
		self.assertEqual(
			self.article.text,
			"4a. cikk – Minta\n(1) Tilos:\na) első pont;\nb) második pont.\n"
			"Második albekezdés.\n(2) A rendelet szerint 10^25.",
		)

	def test_small_article_stays_whole(self):
		chunks = chunk_article(self.article, len, 1000)
		self.assertEqual([chunk.text for chunk in chunks], [self.article.text])

	def test_split_repeats_title_and_lead_in(self):
		chunks = chunk_article(self.article, len, 45)
		self.assertEqual(chunks[0].refs, ["(1) a)"])
		self.assertEqual(chunks[1].refs, ["(1) b)"])
		self.assertEqual(chunks[1].text, "4a. cikk – Minta\n(1) Tilos:\nb) második pont.")


class OlderLayoutTest(unittest.TestCase):
	def test_table_and_dash_points(self):
		self.assertEqual(
			load_sample(OLDER_SAMPLE).text,
			"4. cikk – Fogalmak\nE rendelet alkalmazásában:\n1. „adat”: bármely információ;\n"
			"2. „központ”:\na) a hely;\n(2) Kinevezi:\n— a parlament;\n— a kormány.",
		)


class ActChecks(unittest.TestCase):
	"""Checks that every act must pass. A subclass sets `source` and lists the article numbers."""

	source: Path
	articles: list[Article]

	@classmethod
	def setUpClass(cls):
		if not cls.source.exists():
			raise unittest.SkipTest(f"download {cls.source.name} first, see CLAUDE.md")
		cls.articles = load_articles(cls.source)

	def test_every_article_is_found(self):
		numbers = [article.number for article in self.articles]
		self.assertEqual(len(numbers), len(set(numbers)))
		self.assertEqual(set(numbers), self.expected_articles())

	def expected_articles(self) -> set[str]:
		raise NotImplementedError

	def test_no_text_is_lost_in_parsing(self):
		soup = BeautifulSoup(self.source.read_text(encoding="utf-8"), "lxml")
		for noise in soup.select('p.modref, p.title-article-norm, div.eli-title, a[href^="#E"]'):
			noise.decompose()
		for article in self.articles:
			element = soup.find(id=f"art_{article.number}")
			assert element is not None
			parsed = article.text.split("\n", 1)[1]
			self.assertEqual(letters(parsed), letters(element.get_text()), article.number)

	def test_no_text_is_lost_in_chunking(self):
		for article in self.articles:
			for limit in (800, 2000):
				chunks = chunk_article(article, len, limit)
				found = {line for chunk in chunks for line in chunk.text.split("\n")}
				for line in article.text.split("\n"):
					# A subparagraph can gain its paragraph number in a chunk, or a first one be split from it.
					self.assertTrue(any(letters(line) in letters(other) for other in found), (article.number, line))


class AiActTest(ActChecks):
	source = AI_ACT

	def expected_articles(self):
		return {str(number) for number in range(1, 114)} | {"4a", "60a", "75a", "75b", "75c", "75d"}

	def test_short_title(self):
		self.assertEqual(
			load_title(AI_ACT).short, "(EU) 2024/1689 rendelet (a mesterséges intelligenciáról szóló rendelet)"
		)


class GdprTest(ActChecks):
	"""Points set as tables, and dash points as div.list."""

	source = GDPR

	def expected_articles(self):
		return {str(number) for number in range(1, 100)}


class DsaTest(ActChecks):
	"""Dash points as div.list."""

	source = DSA

	def expected_articles(self):
		return {str(number) for number in range(1, 94)}


del ActChecks  # only its subclasses run


def letters(text):
	"""The text without whitespace, amendment marks, brackets emptied of a footnote, and the power sign."""
	return re.sub(r"\s|\(\s*\)|[►▼][A-Z]\d*|◄|\^", "", text)


if __name__ == "__main__":
	unittest.main()
