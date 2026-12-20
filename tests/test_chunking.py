"""Run with: python -m unittest discover tests"""

import re
import sys
import tempfile
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from chunking import chunk_article, load_articles  # noqa: E402

AI_ACT = ROOT / "data" / "02024R1689-20260727_HU.html"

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


def load_sample():
	with tempfile.TemporaryDirectory() as folder:
		path = Path(folder) / "sample.html"
		path.write_text(f'<html><head><meta charset="utf-8"/></head><body>{SAMPLE}</body></html>', encoding="utf-8")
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


@unittest.skipUnless(AI_ACT.exists(), "download the AI Act first, see CLAUDE.md")
class AiActTest(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.articles = load_articles(AI_ACT)

	def test_every_article_is_found(self):
		expected = {str(number) for number in range(1, 114)} | {"4a", "60a", "75a", "75b", "75c", "75d"}
		self.assertEqual(len(self.articles), len(expected))
		self.assertEqual({article.number for article in self.articles}, expected)

	def test_no_text_is_lost_in_parsing(self):
		soup = BeautifulSoup(AI_ACT.read_bytes(), "lxml")
		for noise in soup.select('p.modref, p.title-article-norm, div.eli-title, a[href^="#E"]'):
			noise.decompose()
		for article in self.articles:
			raw = soup.find(id=f"art_{article.number}").get_text()
			parsed = article.text.split("\n", 1)[1]
			self.assertEqual(letters(parsed), letters(raw), article.number)

	def test_no_text_is_lost_in_chunking(self):
		for article in self.articles:
			for limit in (800, 2000):
				chunks = chunk_article(article, len, limit)
				found = {line for chunk in chunks for line in chunk.text.split("\n")}
				for line in article.text.split("\n"):
					# A subparagraph can gain its paragraph number in a chunk, or a first one be split from it.
					self.assertTrue(any(letters(line) in letters(other) for other in found), (article.number, line))


def letters(text):
	"""The text without whitespace, amendment marks, brackets emptied of a footnote, and the power sign."""
	return re.sub(r"\s|\(\s*\)|[►▼][A-Z]\d*|◄|\^", "", text)


if __name__ == "__main__":
	unittest.main()
