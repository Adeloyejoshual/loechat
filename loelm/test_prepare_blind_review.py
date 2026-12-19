import csv
import json
import tempfile
import unittest
from pathlib import Path

from prepare_blind_review import make_blind_batch


class BlindReviewTests(unittest.TestCase):
    def test_strips_model_names_and_writes_separate_mapping(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reports = []
            for label, responses in (("model-alpha.pt", ["Hello there.", "I do not know."]),
                                     ("model-beta.pt", ["Hi! How can I help?", "I cannot know that."])):
                path = root / f"{label}.json"
                path.write_text(json.dumps({
                    "checkpoint": label,
                    "results": [
                        {"task": "greeting", "prompt": "Hello", "response": responses[0]},
                        {"task": "uncertainty", "prompt": "What is in my room?", "response": responses[1]},
                    ],
                }), encoding="utf-8")
                reports.append(path)
            batch_path, key_path = root / "batches" / "review.csv", root / "private" / "key.json"
            summary = make_blind_batch(reports, batch_path, key_path, seed=31)
            with batch_path.open("r", newline="", encoding="utf-8") as handle:
                batch = list(csv.DictReader(handle))
            key = json.loads(key_path.read_text())
            self.assertEqual(summary["review_items"], 4)
            self.assertEqual(len(batch), 4)
            self.assertEqual(len(key["mapping"]), 4)
            self.assertFalse(any("model-alpha" in line or "model-beta" in line
                                 for line in batch_path.read_text().splitlines()))
            self.assertTrue(all(row["coherence_context_retention"] == "" for row in batch))
            self.assertEqual({item["model"] for item in key["mapping"].values()},
                             {"model-alpha.pt", "model-beta.pt"})
            import os
            if os.name == "posix":
                self.assertEqual(key_path.stat().st_mode & 0o777, 0o600)
                self.assertEqual(key_path.parent.stat().st_mode & 0o777, 0o700)

    def test_rejects_mismatched_case_sets_and_collocated_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first, second = root / "one.json", root / "two.json"
            first.write_text(json.dumps({"checkpoint": "one", "results": [
                {"task": "greeting", "prompt": "Hi", "response": "Hello!"}]}))
            second.write_text(json.dumps({"checkpoint": "two", "results": [
                {"task": "greeting", "prompt": "Hello", "response": "Hi!"}]}))
            with self.assertRaises(ValueError):
                make_blind_batch([first, second], root / "batches" / "review.csv", root / "private" / "key.json")
            shared_path = root / "shared.json"
            with self.assertRaises(ValueError):
                make_blind_batch([first, first], shared_path, shared_path)
            with self.assertRaisesRegex(ValueError, "separate directory trees"):
                make_blind_batch([first, first], root / "batch.csv", root / "key.json")


if __name__ == "__main__":
    unittest.main()
