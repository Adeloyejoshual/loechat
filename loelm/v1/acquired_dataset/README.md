# Acquired corpus — Pride and Prejudice (Standard Ebooks, pinned)

Independently evidenced small corpus: Jane Austen's *Pride and Prejudice*
(1813) in the Standard Ebooks edition at pinned commit
`91ffbebc833e7e4d06730afbb81a6024dc92e7cc`, acquired by
[`../acquire_pride_and_prejudice.py`](../acquire_pride_and_prejudice.py).
This directory is the real-acquisition counterpart of the 20-document
first-party *controls fixture* in [`../pinned_dataset/`](../pinned_dataset/),
which remains a fixture and is not counted as training data. Corpus
expansion lives in the [`huckleberry-finn/`](huckleberry-finn/README.md)
subdirectory (Twain, separately pinned/reviewed), and the independent,
eval-only Frankenstein set lives in
[`../independent_evaluation/`](../independent_evaluation/README.md).

| File | Purpose |
| --- | --- |
| `payloads/chapter-01.txt` … `chapter-61.txt` | Extracted chapter texts (paragraphs only; see extraction rule in `LICENCE_REVIEW.md`) |
| `evidence/LICENSE.md`, `evidence/production-notes.md`, `evidence/colophon.xhtml` | Upstream evidence retained byte-for-byte from the pinned archive |
| `LICENCE_REVIEW.md` | Human permitted-use/restrictions review, provenance chain, reviewer record, quality/separation screen |
| `permission_register.csv` | 61 approved entries (reviewer Adeloye Joshua Damilare, 2027-01-01) bound to exact payload hashes |
| `source_manifest.csv` + `source_manifest.pin.json` | Canonical pinned manifest + pin record |
| `rebuild_report.json` | Two-clean-build comparison (`match`, protected checkpoints verified) |

Pins (also in `LICENCE_REVIEW.md`, outside both files):

- manifest SHA-256: `bd3008e9ccf66a0f921d4c57ac9bc1e71c70b5d7ba98ab1b71a6281117e401e0`
- register SHA-256: `e452c0bd1c3933e9cd03fdbdd30683fb5cbab17955ea9a982f4ac28bd407524e`
- archive SHA-256: `4960ccb39fe118511108f44a64577b467736f7cc1698f61e6f8e84a1601f05c2`

Regenerate payloads only through the acquisition script (it verifies the
pinned archive + licence hashes and writes the register `pending` unless
a human reviewer/date are supplied):

```bash
python loelm/v1/acquire_pride_and_prejudice.py \
  --output-dir loelm/v1/acquired_dataset \
  --reviewer "Adeloye Joshua Damilare" --review-date 2027-01-01
# offline equivalent: --archive <zip of the pinned commit> instead of downloading
```

Then pin, build twice, and compare as in
[`../REPRODUCIBILITY.md`](../REPRODUCIBILITY.md). CI re-verifies these
artifacts end-to-end (pin hashes, evidence hashes, register/manifest/
payload binding, two-build match against `rebuild_report.json`).

Permission-evidenced and reproducible is **not** a training decision:
19th-century prose suitability, scale (~122k words), and evaluation
independence at semantic/source level remain separate human judgements
(see `LICENCE_REVIEW.md`). No tokenizer fitting, pretraining, or SFT has
been run from this corpus.
