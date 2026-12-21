"""Unit tests for the LoeLM Transformer architecture."""

import os
import tempfile
import unittest

import torch

from model import LoeLM, LoeLMConfig


class LoeLMModelTests(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(7)
        self.config = LoeLMConfig(
            max_sequence_length=16,
            embedding_dimension=32,
            attention_heads=4,
            transformer_layers=2,
            dropout=0.0,
        )
        self.model = LoeLM(self.config)

    def test_forward_returns_expected_logits_shape(self):
        input_ids = torch.randint(0, self.config.vocab_size, (2, 8))
        output = self.model(input_ids)
        self.assertEqual(tuple(output["logits"].shape), (2, 8, 259))
        self.assertIsNone(output["loss"])

    def test_masked_loss_only_selects_answer_targets(self):
        input_ids = torch.tensor([[257, 65, 66, 67]])
        target_ids = torch.tensor([[65, 66, 67, 258]])
        mask = torch.tensor([[False, False, True, True]])
        output = self.model(input_ids, target_ids, loss_mask=mask)
        self.assertIsNotNone(output["loss"])
        output["loss"].backward()

    def test_loss_mask_requires_a_valid_selected_target(self):
        input_ids = torch.tensor([[257, 65]])
        targets = torch.tensor([[65, 258]])
        with self.assertRaises(ValueError):
            self.model(input_ids, targets, loss_mask=torch.zeros_like(targets, dtype=torch.bool))

    def test_training_loss_and_backward(self):
        input_ids = torch.randint(0, self.config.vocab_size, (2, 8))
        target_ids = torch.randint(0, self.config.vocab_size, (2, 8))
        output = self.model(input_ids, target_ids)
        self.assertIsNotNone(output["loss"])
        self.assertTrue(torch.isfinite(output["loss"]).item())
        output["loss"].backward()
        self.assertIsNotNone(self.model.token_embedding.weight.grad)

    def test_generation_adds_requested_tokens(self):
        prompt = torch.tensor([[257, 72, 105]], dtype=torch.long)
        generated = self.model.generate(
            prompt,
            max_new_tokens=3,
            temperature=1.0,
            top_k=10,
        )
        self.assertEqual(tuple(generated.shape), (1, 6))
        self.assertTrue(torch.equal(generated[:, :3], prompt))

    def test_min_new_tokens_prevents_immediate_eos_but_allows_eos_afterward(self):
        with torch.no_grad():
            self.model.language_head.weight.zero_()
            self.model.language_head.bias.fill_(-10)
            self.model.language_head.bias[258] = 10
            self.model.language_head.bias[65] = 5

        generated = self.model.generate(
            torch.tensor([[257]], dtype=torch.long),
            max_new_tokens=3,
            min_new_tokens=1,
            temperature=1.0,
            top_k=1,
            eos_token_id=258,
        )
        self.assertEqual(generated[0, 1:].tolist(), [65, 258])

    def test_min_new_tokens_must_not_exceed_maximum(self):
        with self.assertRaises(ValueError):
            self.model.generate(
                torch.tensor([[257]], dtype=torch.long),
                max_new_tokens=1,
                min_new_tokens=2,
            )

    def test_rejects_sequence_longer_than_config(self):
        input_ids = torch.randint(0, self.config.vocab_size, (1, 17))
        with self.assertRaises(ValueError):
            self.model(input_ids)

    def test_checkpoint_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            checkpoint_path = os.path.join(directory, "loelm-test.pt")
            self.model.save_checkpoint(checkpoint_path)
            restored = LoeLM.from_checkpoint(checkpoint_path)
            self.assertEqual(
                restored.count_parameters(),
                self.model.count_parameters(),
            )
            for name, value in self.model.state_dict().items():
                self.assertTrue(
                    torch.equal(value, restored.state_dict()[name]),
                    msg=f"Checkpoint mismatch for {name}",
                )


if __name__ == "__main__":
    unittest.main()
