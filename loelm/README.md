# LoeLM

LoeLM is the language-model project behind LoeChat AI. Its founder and creator is Adeloye Joshua Damilare, who is the author of his original contributions. Third-party materials retain their original authorship, attribution, and licence terms; permissions are recorded per document and do not transfer to unrelated files. The objective is to develop and train model weights from scratch rather than use pretrained Qwen, Llama, GPT, or Gemini model weights.

## Current data-readiness gate

The active candidate manifest now contains 21 document-level records across 17 distinct sources and passes the existing structural, hash, category, source-diversity, and split checks. A 5,000-step English research candidate was trained in isolation and is marked experimental-only; it is not approved for production or serving. Preserve `loelm-en-v2.pt`, production checkpoints, and frozen evaluation data unchanged. Independent human evaluation is still required before deployment consideration. Unresolved sources remain pending or excluded. See [`DATA_READINESS_BASELINE.md`](DATA_READINESS_BASELINE.md) and [`CANDIDATE_CORPUS_BUILD.md`](CANDIDATE_CORPUS_BUILD.md) for provenance and current status.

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


## Transformer model

`model.py` implements a small decoder-only Transformer using PyTorch.
Its weights are initialized randomly; it does not load Qwen, Llama, GPT,
Gemini, or any other pretrained model weights.

The initial configuration is intentionally small:
- 4 Transformer layers
- 4 attention heads
- 128-dimensional token representations
- 256-token context window
- 259-token byte-level vocabulary

The training script can override these settings for small experiments.

## Install training dependency

From the repository root, install the LoeLM dependency:

```bash
python -m pip install -r loelm/requirements.txt
```

PyTorch installation can vary by operating system and hardware. For a
CPU-only experiment, use the CPU build recommended by the official PyTorch
installation selector if the default package is unsuitable.

## Prepare a training text file

Create a UTF-8 plain-text corpus, for example
`loelm/data/training.txt`. Use text you own, have permission to use, or
that is clearly licensed for this purpose. Do not include private messages,
passwords, personal records, or confidential customer information.

The initial byte-level tokenizer needs a relatively large text file because
each UTF-8 byte becomes a token. The 90/10 split also requires the validation
portion to contain more tokens than the selected sequence length.

## Prepare and deduplicate local text files

The preparation tool reads local UTF-8 `.txt` files or directories, normalizes
Unicode and line endings, trims excess whitespace, and removes exact duplicate
paragraphs while preserving their first-seen order. It does not download data,
upload files, or attempt unreliable AI-generated-text detection.

Example (run from the repository root):

```bash
python -m loelm.prepare_data --input ./my_texts --output loelm/data/training.txt
```

You can pass multiple files and directories after `--input`. The default
safety limits are 500 text files and 100 MiB total input. Adjust them
deliberately with `--max-files` and `--max-bytes` if required.

Keep source texts and the generated corpus on your own machine. The
`.gitignore` excludes `loelm/data/` and `loelm/checkpoints/`; do not force-add
private data or model checkpoints to the public repository. Only use original
text, text you have permission to use, or text with a license that permits
model training. Do not include private messages, passwords, personal records,
or confidential customer information.

## Run a small CPU training experiment

From the repository root:

```bash
python -m loelm.train --data loelm/data/training.txt --data-manifest loelm/data/corpus_report.json --device cpu --steps 200
```

For a smaller first test, reduce the context and model dimensions:

```bash
python -m loelm.train --data loelm/data/training.txt --data-manifest loelm/data/corpus_report.json --device cpu --steps 20 --sequence-length 32 --embedding-dimension 32 --attention-heads 4 --layers 1 --batch-size 2
```

The script reports training and validation loss at each evaluation interval
and saves the checkpoint with the lowest observed validation loss to
`loelm/checkpoints/loelm-small.pt` by default. Always provide `--data-manifest`;
the checkpoint records hashes for the corpus, source manifest, optional
initial checkpoint, code revision when available, learning rate, run settings,
best validation loss, and best checkpoint step. Training refuses to overwrite
an existing checkpoint; choose a new filename for each candidate. To continue a compatible model from its weights, pass
`--init-checkpoint path/to/model.pt`; this warm-starts the model with a fresh
optimizer and counts the requested `--steps` as additional training steps. The
starting checkpoint is evaluated too, so continued training never discards it
when later validation loss is worse. The model configuration can be scaled with
`--embedding-dimension`, `--attention-heads`, and `--layers`, but increase one
factor at a time and compare held-out results and resource use; more parameters
or steps do not guarantee better quality. Checkpoints are local output files
and are not committed to Git.

A falling training loss is a useful basic signal, but it does not prove that
the model can answer questions well. Compare validation loss, inspect
generated samples, and evaluate on held-out text before making quality claims.


## Evaluate a trained checkpoint

After training, evaluate the checkpoint against the final 10% of the supplied
text file:

```bash
python -m loelm.evaluate --data loelm/data/training.txt --checkpoint loelm/checkpoints/loelm-small.pt --device cpu
```

The report includes held-out next-token loss, perplexity, and the number of
target tokens scored. By default, it evaluates the final 10% of the input; pass
`--full-data` when the input is a separate, dedicated test corpus to score every
token in it. Lower validation loss/perplexity can indicate better next-token
prediction on that dataset, but these numbers do not prove that LoeLM is a
helpful assistant or that it generalizes to unfamiliar topics. Use a separate,
representative test corpus that was not used for training when making a
stronger quality assessment.

## Train a tokenizer from approved data

The experimental byte-level BPE tokenizer is learned locally from the training
split; it downloads no pretrained vocabulary or model weights. The checkpoint
stores its tokenizer definition, so evaluation and inference use the exact same
token IDs.

```bash
python -m loelm.train_tokenizer \
  --data loelm/data/training.txt \
  --output loelm/checkpoints/tokenizer.json \
  --vocab-size 2048

python -m loelm.train \
  --data loelm/data/training.txt \
  --data-manifest loelm/data/corpus_report.json \
  --tokenizer loelm/checkpoints/tokenizer.json \
  --output loelm/checkpoints/loelm-bpe.pt \
  --device cpu --steps 3000 \
  --embedding-dimension 96 --attention-heads 4 --layers 3
```

## Reproducible English candidate experiment

`prepare_classics.py` builds a provenance report, training corpus, and whole-book
held-out test set from the pinned multilingual-classics-markdown collection.
`create_instruction_data.py` generates all supported two-digit arithmetic
facts with independent fact-level validation/test splits plus a small first-party
chat seed set; `finetune.py` masks prompt tokens and trains only on assistant
responses. Read `EXPERIMENT_REPORT.md` for
licensing caveats and measured results. The manual
`LoeLM English BPE and instruction pilot` workflow runs the digit-split BPE
tokenizer (`--split-digits`), 1.07M-parameter base model with warmup/cosine LR,
`worked_first` arithmetic + `expanded` dialogue dataset, multi-stage fine-tuning
(`--operation-weights`, `--dropout 0.0`, `--save-last`), and full held-out
evaluations, uploading temporary artifacts. Earlier merged-BPE `answer_first`
pilots scored 0.50%–0.82% exact arithmetic; the upgraded `sft-v6-last` candidate
reached **77.97%** (`2,672/3,427`) exact arithmetic (`+` 100.00%, `-` 99.60%,
`*` 91.16%, `/` 30.49%) and **21/40 (52.5%)** on the tightened conversation
rubric (proxy only; manual inspection finds ~12/40 clean coherent replies and
100% zero arithmetic leakage). See `EXPERIMENT_REPORT.md` for full details.
Open-ended chat still requires much more modern text, dialogue data, and model
capacity; do not deploy this research prototype as a general assistant.

To inspect a short generation sample:

```bash
python -m loelm.evaluate --data loelm/data/training.txt --checkpoint loelm/checkpoints/loelm-small.pt --device cpu --sample-prompt "Hello" --sample-tokens 60
```

## Live Python check against a running LoeLM service

Start the protected LoeLM inference service with its explicitly selected checkpoint and `LOELM_API_KEY` (see `inference.py`). Then set the URL to that inference service—not the LoeChat web app—and provide the same API key without committing it:

```bash
export AI_MODEL_URL=http://127.0.0.1:8124
export AI_MODEL_API_KEY='your-existing-32-character-or-longer-LoeLM-key'
printf 'A\n' | python loelm/live_check.py
```

`live_check.py` calls `/health` and authenticated `/generate`, then prints the loaded experiment/checkpoint hash, raw generated response, and inference diagnostics. It does not print the prompt or key and does not call an external model API. For a remote service, use its private HTTPS inference URL and keep the key in a secret manager or local environment, never in source control. A diagnostic flag indicates a mechanical symptom; a clean check does not establish that the answer is meaningful or correct.

A randomly initialized or barely trained checkpoint may produce meaningless
text. Do not deploy it to users as an AI assistant. Treat validation loss as a
model-selection signal, not a safety or capability score. Keep a separate test
corpus that is never used for training or checkpoint selection, review generated
samples, and compare every candidate to the current best before promoting it.
The inference module can load a local checkpoint, but this research prototype
has no automatic production promotion/deployment process. Do not replace a
serving model solely because training completed or loss decreased.
