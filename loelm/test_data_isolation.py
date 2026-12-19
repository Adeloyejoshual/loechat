import tempfile
import unittest
from pathlib import Path

from data_isolation import EVALUATION_ROOT, reject_evaluation_training_input


class EvaluationIsolationTests(unittest.TestCase):
    def test_rejects_paths_inside_frozen_evaluation_directory(self):
        with self.assertRaisesRegex(ValueError, "must remain independent"):
            reject_evaluation_training_input(EVALUATION_ROOT / "conversation.jsonl")

    def test_allows_separate_training_data(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "train.txt"
            path.write_text("training-only text", encoding="utf-8")
            reject_evaluation_training_input(path)


if __name__ == "__main__":
    unittest.main()
