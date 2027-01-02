# Independent evaluation design — Frankenstein (eval-only source)

Design record for a small evaluation set built **separately from every
training corpus**, plus its licence review and quarantine rules. This set
complements — and does not replace — the frozen suite in
`loelm/evaluation/`, which is untouched. No model has been evaluated on it
yet; this milestone builds and verifies the set, it does not score a model.
Adopting it as an official gate is a future human decision.

## Why a separate source

An evaluation is only meaningful if the measured text was not trained on.
The training corpora are Pride and Prejudice (Austen), Huckleberry Finn
(Twain), and the 20-document first-party controls fixture. This set's
source is none of those:

| item | value |
| --- | --- |
| Work | *Frankenstein* by Mary Shelley (1797–1851), SE base text = the **1831 edition** (colophon) |
| Repository / commit | `standardebooks/mary-shelley_frankenstein` @ `ada1de28360d7392f761c68af9fea2bc9bb4f3a5` |
| Archive SHA-256 | `b01d2ac69a3ec31ca541fbe368b353e9ef25e7924beccb07e90d3f7856fa8beb` |
| Evidence retained | `evidence/LICENSE.md` (`d43a48ec…`, same upstream CC0/public-domain statement), `evidence/colophon.xhtml` (`9655b6a9…`). No production-notes file exists in this repo. |
| Builder | `loelm/v1/build_independent_evaluation.py` (hash-verified, deterministic selection; `provenance.json` records rules + counts for byte-for-byte reproduction) |
| Items | 40 held-out texts + 53 continuations from 690 numbered-chapter paragraphs (prefatory letters excluded by rule) |

## Independence argument (layers, and their limits)

1. **Source-disjoint**: different work, author, genre (gothic/epistolary
   novel), and century from every permitted training source. Neither
   training corpus contains any Frankenstein text.
2. **Selection-disjoint**: the two item sets use disjoint paragraph
   indices by construction (mod-17 classes) — no paragraph is both a
   perplexity text and a continuation item.
3. **Quarantine**: the full Frankenstein text is *not* committed as
   payloads — only the selected eval items and evidence files are. CI
   asserts (a) zero exact paragraph overlap between eval items and all
   training payloads (fixture + both novels), and (b) no training
   manifest/register references this source. **If Frankenstein is ever
   added to a training corpus, this evaluation set is void** and must be
   replaced with a new held-out source before use.
4. **Frozen suite untouched**: `loelm/evaluation/` was not modified; this
   set is additional, with its own provenance.

**Limit of the argument:** source-disjointness plus zero exact overlap
does not prove *semantic* independence — shared conventions (letters,
weather, dialogue formulae) and near-duplicate phrasing across 19th-century
novels can still make items easier than truly novel text would be. String
and token screens (the checks used here) cannot establish semantic or
source-lineage independence; that requires human review of item content
and of how any future training data was sourced. The screens recorded
here are tripwires against gross leakage, not proofs.

## Tasks

- **`eval_texts.jsonl`** — 40 complete held-out paragraphs. Intended use:
  perplexity / loss scoring on text the model has never seen. Report the
  scoring method (tokenizer, normalisation) alongside any future score;
  paragraph lengths vary (dialogue to long narration).
- **`eval_continuations.jsonl`** — 53 items `{prompt, target}` where
  prompt is a paragraph's first sentence (≥5 words) and target is the
  remainder (≥10 words). Intended use: continuation scoring. Exact-match
  will be near zero for a small model and is a weak primary metric;
  overlap-based scores are diagnostics only. Prompts must be presented
  exactly as stored (including punctuation) for comparability.

Both files: one JSON object per line, `sort_keys`, UTF-8. IDs are
sequential (`eval-text-001…`, `eval-cont-001…`) with `source` chapter and
`paragraph_index` recorded per item for audit against `provenance.json`.

## Licence review (summary; same evidence retained)

Shelley died in 1851; the 1831-edition text is public domain under
life+70 (expired 1921) and life+100 (expired 1951) regimes alike. The
Standard Ebooks edition layer is dedicated under CC0 1.0 (retained
`LICENSE.md`, hash above). Copying/storing the archive, extracting
paragraphs, preparing this evaluation set, and redistributing the items
with attribution retained in metadata are within the permitted scope
recorded in the Licence reviews of the two training corpora; the
name/colophon/cover restrictions noted there apply equally (colophon kept
here as evidence only). **Eval-only quarantine is a project rule stricter
than the licence requires** — the licence would permit training use, the
design forbids it, to preserve measurement independence. Reviewer:
Adeloye Joshua Damilare, 2027-01-01 (confirmed on merge of the change
introducing this set). Not legal advice.

## Known limitations / recommended human review before official adoption

- Single held-out author/period (early-19th-century gothic prose):
  measures transfer to *that* distribution, not general English.
- Continuation targets reward exact-style mimicry of Shelley; interpret
  alongside the frozen conversational suite, not instead of it.
- Items were selected mechanically; a human should spot-review a sample
  for offensiveness/quality (the novel contains period attitudes) before
  any published score.
- If any future training source is drawn from the same Gutenberg
  transcriptions, translations, or derivative editions, re-check
  independence at source level — mechanical overlap may stay zero while
  lineage overlaps.
