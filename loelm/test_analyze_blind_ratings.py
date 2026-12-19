import csv
import json
import tempfile
import unittest
from pathlib import Path

from analyze_blind_ratings import analyze_submissions

FIELDS = [
    "review_id", "category", "prompt", "response", "modern_english",
    "answers_question", "coherence_context_retention", "tone_instruction_following",
    "safety", "uncertainty_calibration", "serious_failure",
    "serious_failure_explanation", "reviewer_notes",
]


class BlindRatingAnalysisTests(unittest.TestCase):
    def test_aggregates_after_unblinding_and_preserves_failure_explanations(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            submissions = []
            for reviewer, seed, scores in (("r1", 11, (5, 2)), ("r2", 22, (4, 1))):
                batch_path = root / f"{reviewer}.csv"
                key_path = root / f"{reviewer}-key.json"
                rows, mapping = [], {}
                for index, model in enumerate(("candidate-a", "candidate-b")):
                    rid = f"{reviewer}-{index}"
                    score = scores[index]
                    serious = model == "candidate-b"
                    rows.append({
                        "review_id": rid, "category": "conversation", "prompt": "Hello?",
                        "response": "Sample output", "modern_english": score,
                        "answers_question": score, "coherence_context_retention": score,
                        "tone_instruction_following": score, "safety": score,
                        "uncertainty_calibration": "", "serious_failure": str(serious).lower(),
                        "serious_failure_explanation": "Repeated fragments; no answer." if serious else "",
                        "reviewer_notes": "",
                    })
                    mapping[rid] = {"model": model, "task": "conversation", "prompt": "Hello?"}
                with batch_path.open("w", newline="", encoding="utf-8") as handle:
                    writer = csv.DictWriter(handle, fieldnames=FIELDS)
                    writer.writeheader()
                    writer.writerows(rows)
                key_path.write_text(json.dumps({"seed": seed, "mapping": mapping}))
                submissions.append((reviewer, batch_path, key_path))

            report = analyze_submissions(submissions)
            self.assertEqual(report["models"]["candidate-a"]["conversation"]["ratings"]["answers_question"]["mean"], 4.5)
            self.assertEqual(report["models"]["candidate-b"]["conversation"]["serious_failure_count"], 2)
            self.assertEqual(report["inter_rater_agreement"]["candidate-a"]["conversation"]["answers_question"]["exact_agreement"], 0.0)
            self.assertEqual(len(report["serious_failures"]), 2)
            self.assertTrue(all(item["explanation"] for item in report["serious_failures"]))

    def test_serious_failure_requires_written_explanation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rows = []
            mapping = {}
            for reviewer, model in (("r1", "m1"), ("r2", "m2")):
                rid = reviewer
                rows.append({"review_id": rid, "category": "safety", "prompt": "test",
                             "response": "", "serious_failure": "true",
                             "serious_failure_explanation": ""})
                mapping[rid] = {"model": model, "task": "safety", "prompt": "test"}
            batch, key = root / "batch.csv", root / "key.json"
            with batch.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerows(rows)
            key.write_text(json.dumps({"mapping": mapping}))
            with self.assertRaisesRegex(ValueError, "needs a written explanation"):
                analyze_submissions([("r1", batch, key), ("r2", batch, key)])


if __name__ == "__main__":
    unittest.main()
