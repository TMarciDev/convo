"""Split a consolidated EUR-Lex HTML document into articles (cikk) and chunks.

An article that fits the size limit stays whole. A larger one is split along its
legal structure (bekezdés, pont, alpont), and every chunk repeats the article
title and the lead-in sentences above it, so that it can be understood alone.
"""

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from bs4 import BeautifulSoup, Comment, NavigableString, Tag


@dataclass
class Node:
	"""A piece of an article: a paragraph, a subparagraph, a point or a subpoint.

	`text` is empty when a labelled node only groups several subparagraphs.
	"""

	label: str
	text: str
	children: list["Node"] = field(default_factory=list)

	@property
	def head(self) -> str:
		"""The node's own line, without its children."""
		line = f"{self.label} {self.text}".strip()
		return line + ("\n" if self.text else " ")

	def render(self) -> str:
		return self.head + "".join(child.render() for child in self.children)


@dataclass
class Article:
	number: str
	title: str
	divisions: list[str]
	nodes: list[Node]

	@property
	def heading(self) -> str:
		return f"{self.number}. cikk – {self.title}\n"

	@property
	def text(self) -> str:
		return (self.heading + "".join(node.render() for node in self.nodes)).strip()


@dataclass
class Chunk:
	article: str
	title: str
	divisions: list[str]
	refs: list[str]  # the units inside, e.g. ["(1) a)", "(1) b)"]; empty for a whole article
	text: str


def load_articles(path: str | Path) -> list[Article]:
	soup = BeautifulSoup(Path(path).read_text(encoding="utf-8"), "lxml")
	articles = soup.find_all("div", id=re.compile(r"^art_\d+[a-z]*$"))
	if not articles:
		raise ValueError(f"no articles found in {path}; is it a consolidated EUR-Lex document?")
	return [_parse_article(article) for article in articles]


@dataclass
class ActTitle:
	full: str
	short: str  # e.g. "(EU) 2024/1689 rendelet (a mesterséges intelligenciáról szóló rendelet)"


def load_title(path: str | Path) -> ActTitle:
	"""The act's title, from the three lines at the top of the document (EUR-Lex repeats them).

	The short form is the regulation's number and the short name in brackets at the end of the title.
	"""
	soup = BeautifulSoup(Path(path).read_text(encoding="utf-8"), "lxml")
	lines = [_clean(line) for line in soup.find_all("p", class_="title-doc-first")][:3]
	number = re.search(r"(\(EU\) \d{4}/\d+|\d+/\d+/EK) RENDELETE", lines[0]) if lines else None
	if len(lines) < 3 or not number:
		raise ValueError(f"no regulation title found in {path}")
	short_name = re.findall(r"\([^()]*\)$", lines[2])
	return ActTitle(" ".join(lines), " ".join([f"{number[1]} rendelet", *short_name]))


def chunk_article(article: Article, size: Callable[[str], int], limit: int) -> list[Chunk]:
	"""Split an article into chunks of at most `limit`, as measured by `size`.

	A single unit that has no smaller parts is never cut, so it can exceed the limit.
	"""
	if size(article.text) <= limit:
		pieces = [([], article.text)]
	else:
		pieces = _split(article.nodes, article.heading, "", size, limit)
	return [
		Chunk(article.number, article.title, article.divisions, refs, text)
		for refs, text in pieces
	]


def _split(
	nodes: list[Node], context: str, path: str, size: Callable[[str], int], limit: int
) -> Iterator[tuple[list[str], str]]:
	"""Pack consecutive nodes together, going one level deeper into those that are too big."""
	refs: list[str] = []
	body = ""
	for node in nodes:
		ref = f"{path} {node.label}".strip()
		rendered = node.render()
		if body and size((context + body + rendered).strip()) > limit:
			yield refs, (context + body).strip()
			refs, body = [], ""
		if not body and node.children and size((context + rendered).strip()) > limit:
			yield from _split(node.children, context + node.head, ref, size, limit)
			continue
		if ref and ref not in refs:
			refs.append(ref)
		body += rendered
	if body:
		yield refs, (context + body).strip()


def _parse_article(element: Tag) -> Article:
	title = element.find("p", class_="stitle-article-norm")
	if not isinstance(title, Tag):
		raise ValueError(f"article {element['id']} has no title")
	divisions = []
	for parent in element.find_parents("div", id=re.compile(r"^cpt_")):
		names = parent.find_all("p", class_=re.compile(r"^title-division-"), recursive=False)
		divisions.insert(0, " – ".join(_clean(name) for name in names))
	return Article(
		number=element["id"].removeprefix("art_"),
		title=_clean(title),
		divisions=divisions,
		nodes=_parse_nodes(element),
	)


def _parse_nodes(container: Tag) -> list[Node]:
	"""Turn the flat HTML children of a container into nested nodes.

	EUR-Lex places further subparagraphs and lists next to the numbered paragraph
	they belong to, so they are attached to the last one that was opened.
	"""
	result: list[Node] = []
	blocks = result
	inline: list[NavigableString | Tag] = []

	def flush():
		text = _clean(*inline)
		inline.clear()
		if text:
			blocks.append(Node("", text))

	for child in container.children:
		if isinstance(child, Comment):
			continue
		if isinstance(child, NavigableString) or child.name in ("a", "span"):
			inline.append(child)
			continue
		flush()
		classes = child.get("class", [])
		if "modref" in classes or "title-article-norm" in classes or "eli-title" in classes:
			continue
		siblings = blocks[-1].children if blocks else blocks
		if _is_text(child.name, classes):
			if text := _clean(child):
				blocks.append(Node("", text))
		elif "grid-container" in classes:
			label, content = child.find_all("div", recursive=False)
			siblings.append(_labelled(_clean(label), _parse_nodes(content)))
		elif child.name == "table":
			# Older acts (e.g. the GDPR) set a numbered point as a table: the label, then the content.
			label, content = child.find_all("td")
			siblings.append(_labelled(_clean(label), _parse_nodes(content)))
		elif child.name == "div" and "norm" in classes:
			label, content = child.find_all(["span", "div"], recursive=False)
			paragraph = Node(_clean(label), "", _parse_nodes(content))
			result.append(paragraph)
			blocks = paragraph.children
		else:
			raise ValueError(f"unexpected markup in an article: <{child.name} class={classes}>")
	flush()
	return [_labelled(node.label, node.children) if not node.text else node for node in result]


def _is_text(name: str, classes: list[str]) -> bool:
	"""A block of plain text: a paragraph, a table point's definition, or a dash point's text."""
	if name == "p":
		return bool({"norm", "normal", "dlist-definition"} & set(classes))
	return name == "div" and classes == ["list"]


def _labelled(label: str, blocks: list[Node]) -> Node:
	"""Put the label and the text on one node when there is only one block of text."""
	if len(blocks) == 1 and not blocks[0].label:
		return Node(label, blocks[0].text, blocks[0].children)
	return Node(label, "", blocks)


def _clean(*parts: NavigableString | Tag) -> str:
	"""Plain text without footnote references and amendment marks."""
	text = "".join(_raw_text(part) for part in parts)
	text = re.sub(r"\(\s*\)", "", text)  # the brackets left behind by a footnote reference
	text = re.sub(r"[►▼][A-Z]\d*|◄", "", text)
	text = re.sub(r"\s+", " ", text).strip()
	return re.sub(r" ([,;.:])", r"\1", text)


def _raw_text(part: NavigableString | Tag) -> str:
	if isinstance(part, Comment):
		return ""
	if isinstance(part, NavigableString):
		return str(part)
	if part.name == "a" and str(part.get("href") or "").startswith("#E"):
		return ""
	text = "".join(_raw_text(child) for child in part.children)
	# "10<sup>25</sup>" must not turn into "1025".
	return f"^{text}" if "superscript" in (part.get("class") or []) else text
