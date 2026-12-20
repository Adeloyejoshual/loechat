import tempfile
import unittest
from pathlib import Path

from checkpoint_guard import (
    reject_experimental_checkpoint,
    require_output_under,
    require_pt_checkpoint,
)


class CheckpointGuardTests(unittest.TestCase):
    def test_experimental_output_must_stay_in_isolated_run_directory(self):
        root = Path("loelm/experimental_runs")
        self.assertTrue(
            require_output_under(root, root / "candidate.pt").is_relative_to(root.resolve())
        )
        for output in (Path("loelm/checkpoints/replacement.pt"), root):
            with self.subTest(output=output), self.assertRaisesRegex(ValueError, "isolated run directory"):
                require_output_under(root, output)
        with self.assertRaisesRegex(ValueError, r"\.pt checkpoint extension"):
            require_output_under(root, root / "dataset.txt")

    def test_rejects_experimental_only_checkpoint_metadata(self):
        with self.assertRaisesRegex(RuntimeError, "cannot be loaded"):
            reject_experimental_checkpoint({"experimental_only": True})
        reject_experimental_checkpoint({"experimental_only": False})
        reject_experimental_checkpoint({"model_type": "LoeLM"})

    def test_rejects_invalid_checkpoint_metadata(self):
        with self.assertRaisesRegex(RuntimeError, "metadata is invalid"):
            reject_experimental_checkpoint(None)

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
