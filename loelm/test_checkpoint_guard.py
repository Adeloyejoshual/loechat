import tempfile
import unittest
from pathlib import Path

from checkpoint_guard import require_pt_checkpoint


class CheckpointGuardTests(unittest.TestCase):
    def test_requires_explicit_path(self):
        with self.assertRaisesRegex(RuntimeError, "must explicitly select"):
            require_pt_checkpoint(None)

    def test_rejects_dataset_and_manifest_extensions(self):
        for suffix in (".csv", ".txt", ".json", ".jsonl", ".bin"):
            with self.subTest(suffix=suffix), self.assertRaisesRegex(RuntimeError, r"\.pt"):
                require_pt_checkpoint(Path(f"checkpoint{suffix}"))

    def test_requires_existing_pt_file(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.pt"
            with self.assertRaisesRegex(RuntimeError, "not found"):
                require_pt_checkpoint(missing)

            checkpoint = Path(directory) / "checkpoint.pt"
            checkpoint.write_bytes(b"not a valid LoeLM checkpoint")
            self.assertEqual(require_pt_checkpoint(checkpoint), checkpoint)


if __name__ == "__main__":
    unittest.main()
