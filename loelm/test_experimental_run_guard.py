import unittest
from pathlib import Path

from experimental_run_guard import validate_experimental_run_options


class ExperimentalRunGuardTests(unittest.TestCase):
    def test_accepts_only_the_pinned_single_source_default_configuration(self):
        validate_experimental_run_options(
            init_checkpoint=None,
            validation_data=None,
            tokenizer=None,
        )

    def test_rejects_warm_starting_any_existing_checkpoint(self):
        with self.assertRaisesRegex(ValueError, "warm-starting any checkpoint is disabled"):
            validate_experimental_run_options(
                init_checkpoint=Path("loelm/checkpoints/loelm-en-v2.pt"),
                validation_data=None,
                tokenizer=None,
            )

    def test_rejects_extra_validation_corpus(self):
        with self.assertRaisesRegex(ValueError, "extra validation corpora are not allowed"):
            validate_experimental_run_options(
                init_checkpoint=None,
                validation_data=Path("extra-validation.txt"),
                tokenizer=None,
            )

    def test_rejects_external_tokenizer(self):
        with self.assertRaisesRegex(ValueError, "external/tokenizer-training data"):
            validate_experimental_run_options(
                init_checkpoint=None,
                validation_data=None,
                tokenizer=Path("tokenizer.json"),
            )


if __name__ == "__main__":
    unittest.main()
