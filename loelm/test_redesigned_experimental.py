import unittest
from argparse import Namespace
from train_redesigned_experimental import (
    PIPELINE_ROOT, MANIFEST, TRAIN_DATA, VALIDATION_DATA, TOKENIZER,
    validate_exact_inputs,
)


class RedesignedExperimentalGuardTests(unittest.TestCase):
    def args(self, **changes):
        data=dict(data=TRAIN_DATA,validation_data=VALIDATION_DATA,data_manifest=MANIFEST,
                  tokenizer=TOKENIZER,init_checkpoint=None,sequence_length=576,
                  output=PIPELINE_ROOT/'not-created.pt')
        data.update(changes)
        return Namespace(**data)

    def test_missing_pinned_inputs_fail_closed(self):
        with self.assertRaisesRegex(FileNotFoundError, 'Required pinned train input missing'):
            validate_exact_inputs(self.args())

    def test_rejects_warm_start_and_short_context(self):
        with self.assertRaisesRegex(ValueError,'warm-start'):
            validate_exact_inputs(self.args(init_checkpoint=MANIFEST))
        with self.assertRaisesRegex(ValueError,'at least 512'):
            validate_exact_inputs(self.args(sequence_length=256))

    def test_rejects_nonisolated_output(self):
        with self.assertRaises(ValueError):
            validate_exact_inputs(self.args(output=MANIFEST.with_suffix('.pt')))

if __name__=='__main__':unittest.main()
