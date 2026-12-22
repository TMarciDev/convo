"""Which questions the load test sends: every dataset, the named ones, or an even sample."""

import json
import tempfile
import unittest
from pathlib import Path

from eval.load import load_questions, sample


class LoadQuestionsTest(unittest.TestCase):
	def setUp(self):
		self.folder = Path(tempfile.mkdtemp())
		for name, ids in {"qa-a": ["a:1", "a:2"], "qa-b": ["b:1"], "qa-e": ["e:1", "e:2"]}.items():
			lines = [json.dumps({"id": id, "question": f"Q {id}", "answer": f"A {id}"}) for id in ids]
			(self.folder / f"{name}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
		(self.folder / "notes.jsonl").write_text(json.dumps({"id": "x"}) + "\n", encoding="utf-8")  # not a dataset

	def test_every_dataset_by_default_in_file_order(self):
		rows = load_questions(self.folder)
		self.assertEqual([row["id"] for row in rows], ["a:1", "a:2", "b:1", "e:1", "e:2"])
		self.assertEqual(rows[2]["dataset"], "qa-b")

	def test_only_the_named_datasets(self):
		self.assertEqual([row["id"] for row in load_questions(self.folder, ["qa-e"])], ["e:1", "e:2"])
		self.assertEqual([row["id"] for row in load_questions(self.folder, ["qa-e", "qa-b"])], ["b:1", "e:1", "e:2"])

	def test_an_unknown_dataset_is_an_error_that_lists_the_datasets(self):
		with self.assertRaises(FileNotFoundError) as caught:
			load_questions(self.folder, ["qa-z"])
		self.assertIn("qa-a, qa-b, qa-e", str(caught.exception))

	def test_a_sample_is_spread_evenly_over_the_rows(self):
		self.assertEqual([row["id"] for row in sample(load_questions(self.folder), 3)], ["a:1", "a:2", "e:1"])


if __name__ == "__main__":
	unittest.main()
