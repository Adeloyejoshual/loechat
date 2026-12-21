import json
import tempfile
import unittest
from pathlib import Path

from loelm.build_quality_recovery_sft import prepare_split


class QualityRecoveryDatasetTests(unittest.TestCase):
    def test_filters_unlicensed_unbounded_and_non_taskmaster_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.jsonl"
            output = root / "out.jsonl"
            rows = [
                {"source": "google-taskmaster", "license": "CC-BY-4.0", "category": "tm_flights", "prompt": "User: Need a flight.\nAssistant:", "response": "Certainly."},
                {"source": "loelm-original", "license": "repo-first-party", "prompt": "User: Hey\nAssistant:", "response": "Hello there!"},
                {"source": "google-taskmaster", "license": "CC-BY-4.0", "prompt": "User: Ask\nAssistant:", "response": "x" * 101},
            ]
            source.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            report = prepare_split(source, output, max_response_bytes=100)
            saved = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(report["source_rows"], 3)
            self.assertEqual(report["selected_rows"], 1)
            self.assertEqual(saved[0]["source"], "google-taskmaster")
            self.assertEqual(report["rejected_rows"]["not-approved-taskmaster-source"], 1)
            self.assertEqual(report["rejected_rows"]["response-exceeds-supervision-budget"], 1)


if __name__ == "__main__":
    unittest.main()
