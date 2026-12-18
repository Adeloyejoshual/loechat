# LoeLM

LoeLM is the language-model project behind LoeChat AI. The objective is to
develop and train model weights from scratch rather than use pretrained
Qwen, Llama, GPT, or Gemini model weights.

## Development stages

1. **Tokenizer** — convert text into token IDs. The first implementation is
   byte-level UTF-8 with reserved PAD, BOS, and EOS IDs.
2. **Dataset pipeline** — prepare licensed, permitted, and original text for
   training; remove duplicates and protect personal information.
3. **Model architecture** — implement a small decoder-only Transformer in
   PyTorch with randomly initialized weights.
4. **Training and evaluation** — train small experiments on CPU first, then
   measure quality and resource needs before considering GPU hardware.
5. **Inference service** — expose the trained LoeLM model to the LoeChat
   backend through a separate model service.

## Current tokenizer

The vocabulary contains 259 IDs:

- 0–255: UTF-8 byte values
- 256: PAD
- 257: BOS (beginning of sequence)
- 258: EOS (end of sequence)

This byte-level tokenizer is intentionally simple and is not yet optimized
for training efficiency. It can represent any Unicode text, but often uses
more tokens than a learned subword tokenizer.

## Run tokenizer tests

From the repository root, with Python 3 installed:

```bash
python -m unittest discover -s loelm -p "test_*.py"
```

No pretrained model weights or external AI API are used by this tokenizer.

## Important

A tokenizer is not an AI model by itself. LoeLM does not generate intelligent
answers yet. Training data, a Transformer model, training compute, evaluation,
and an inference runtime are still required.
