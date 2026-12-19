import tempfile
import unittest
from pathlib import Path

from bpe_tokenizer import LoeLMBPETokenizer, train_bpe_tokenizer
from tokenizer import tokenizer_from_config


class LoeLMBPETokenizerTests(unittest.TestCase):
    def test_trains_round_trips_unicode_and_restores_checkpoint_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            corpus = root / "train.txt"
            tokenizer_path = root / "tokenizer.json"
            corpus.write_text(
                "Own weights, own vocabulary. Café and naïve reasoning! " * 80,
                encoding="utf-8",
            )
            report = train_bpe_tokenizer(corpus, tokenizer_path, vocab_size=512)
            tokenizer = LoeLMBPETokenizer.from_file(tokenizer_path)
            text = "LoeLM: café, naïve, π, λ!"
            tokens = tokenizer.encode(text, add_bos=True, add_eos=True)
            self.assertEqual(tokens[0], tokenizer.bos_token_id)
            self.assertEqual(tokens[-1], tokenizer.eos_token_id)
            self.assertEqual(tokenizer.decode(tokens), text)
            self.assertEqual(tokenizer.decode(tokens[1:-1]), text)
            restored = tokenizer_from_config(tokenizer.checkpoint_config())
            self.assertEqual(restored.encode(text), tokenizer.encode(text))
            self.assertEqual(report["vocab_size"], tokenizer.vocab_size)

    def test_rejects_too_small_vocabulary_and_empty_input(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            corpus = root / "train.txt"
            output = root / "tokenizer.json"
            corpus.write_text("Some text", encoding="utf-8")
            with self.assertRaises(ValueError):
                train_bpe_tokenizer(corpus, output, vocab_size=259)
            corpus.write_text("", encoding="utf-8")
            with self.assertRaises(ValueError):
                train_bpe_tokenizer(corpus, output)


if __name__ == "__main__":
    unittest.main()
