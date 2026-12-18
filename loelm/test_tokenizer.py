"""Unit tests for the LoeLM tokenizer."""

import unittest

from tokenizer import (
    BOS_TOKEN_ID,
    EOS_TOKEN_ID,
    PAD_TOKEN_ID,
    VOCAB_SIZE,
    LoeLMTokenizer,
)


class LoeLMTokenizerTests(unittest.TestCase):
    def setUp(self):
        self.tokenizer = LoeLMTokenizer()

    def test_ascii_round_trip(self):
        text = "Hello, LoeChat!"
        self.assertEqual(self.tokenizer.decode(self.tokenizer.encode(text)), text)

    def test_unicode_round_trip(self):
        text = "Ẹ káàbọ̀! How far? 你好 🌍"
        self.assertEqual(self.tokenizer.decode(self.tokenizer.encode(text)), text)

    def test_special_tokens(self):
        tokens = self.tokenizer.encode("Hi", add_bos=True, add_eos=True)
        self.assertEqual(tokens[0], BOS_TOKEN_ID)
        self.assertEqual(tokens[-1], EOS_TOKEN_ID)
        self.assertEqual(self.tokenizer.decode(tokens), "Hi")

    def test_vocabulary_size(self):
        self.assertEqual(VOCAB_SIZE, 259)
        self.assertEqual(self.tokenizer.vocab_size, 259)
        self.assertEqual(PAD_TOKEN_ID, 256)

    def test_rejects_unknown_token(self):
        with self.assertRaises(ValueError):
            self.tokenizer.decode([999])

    def test_rejects_non_string_input(self):
        with self.assertRaises(TypeError):
            self.tokenizer.encode(123)


if __name__ == "__main__":
    unittest.main()
