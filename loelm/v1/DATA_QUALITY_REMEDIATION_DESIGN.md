# Milestone 55A — Data Quality Remediation Design (decision report)

**Status: investigation/proposal only. Nothing in this document is approved
yet, and nothing has been implemented.** No corpus payload, manifest,
register, or licence evidence was modified; no normalization or extraction
change was made; no tokenizer was fitted; no training occurred; protected
checkpoints, the frozen evaluation set, and the controls fixture are
untouched. Implementation (55B) requires explicit human approval of the
decisions in §5.

Measurements are reproducible via
`loelm/v1/analyze_data_quality.py` →
`loelm/v1/data_quality_analysis_55a.json` (re-run commands in §7). Archive
hashes re-verified during analysis: both pinned Standard Ebooks archives
re-downloaded byte-identical (SHA-256 `4960ccb3…`, `7f070b76…`).

---

## 1. U+2060 word-joiner handling

### Evidence (implementation)

- Origin: Standard Ebooks XHTML uses U+2060 WORD JOINER (from `&#x2060;`)
  to forbid a line break before an em dash. The extractor
  (`loelm/v1/acquire_pride_and_prejudice.py:72`, `ParagraphExtractor`)
  decodes entities and collapses whitespace but does not touch U+2060, so
  it flows verbatim into payloads.
- Builder interaction: `is_low_quality_document`
  (`loelm/v1/prepare_dataset_v1.py:63-95`) counts characters with
  `not ch.isprintable()`; U+2060 is non-printable in Python, so paragraphs
  with >2% joiners are rejected as `high_non_printable_ratio`.
- Scale (measured): Pride and Prejudice **520** joiners in 370 paragraphs /
  58 of 61 files; Huckleberry Finn **984** in 612 paragraphs / 42 of 43 files.

### Context distribution (measured, following character)

| context | Pride & Prejudice | Huckleberry Finn |
| --- | --- | --- |
| before em dash (`—`) | 508 | 984 |
| before alphanumeric | 12 | 0 |
| anything else | 0 | 0 |

The 12 retained-pattern cases are all `⸺⁠shire` (long dash + joiner +
“shire”, Austen's redacted regiment name) — a genuine intra-word use
preventing a break between dash and suffix. Every other joiner sits
immediately before an em dash, where its only function is line-break
suppression in rendered HTML — invisible and semantically inert in plain
training text.

### Tokenization effect (measured)

Encoding all joiner-bearing paragraphs with the **existing legacy
512-vocab tokenizer** (analysis only; nothing fitted):

| policy | PP tokens | Δ vs retain | Huck tokens | Δ vs retain |
| --- | --- | --- | --- | --- |
| retain | 108,757 | — | 152,803 | — |
| remove all | 107,197 | **−1,560 (−1.43%)** | 149,851 | **−2,952 (−1.93%)** |
| context-aware* | 107,233 | −1,524 (−1.40%) | 149,851 | −2,952 (−1.93%) |

\* remove unless the next character is alphanumeric. Savings are exactly
3 tokens per removed joiner (its 3 UTF-8 bytes E2 81 A0 form separate
byte-level tokens; the legacy BPE has no merge for it). At a future
8,192-vocab BPE the absolute saving will differ, but the mechanism (a
content-free character costing multiple tokens and potentially being
*generated* by a trained model as invisible noise) is the same.
Filter interaction (measured): 3 PP + 6 Huck paragraphs are rejected
*solely* for `high_non_printable_ratio` despite passing length checks;
joiner removal would pass all 9.

### Options compared

| option | meaning/rendering | tokenization | filter effect | risk |
| --- | --- | --- | --- | --- |
| **Retain** (status quo) | faithful to edition; joiner invisible in training text | +3 tokens/joiner; model may learn to emit joiners | loses 9 paras to non-printable ratio | wasted context; invisible-char generation |
| **Remove all** | no semantic change (zero-width, non-joining in the linguistic sense); loses line-break hint irrelevant to plain text | max saving | recovers the 9 paras | also removes the 12 `⸺⁠shire` break guards — harmless in plain text, but a blanket rewrite |
| **Context-aware** (remove unless before alphanumeric) | preserves intra-word uses (`⸺⁠shire`), removes dash-adjacent ones | saves 1,492/1,504 joiners (99.2% of the remove-all saving) | recovers the same 9 paras (all dash-adjacent) | one more rule to document/test; negligible |

**Proposed decision R1:** context-aware removal **at extraction time for
future generations only** (§5). Existing pinned payloads are *not*
rewritten — any change alters 58/61 PP and 42/43 Huck payload hashes, so
it necessarily means new pinned generations with re-review/re-pin/rebuild.

## 2. Nested blockquote extraction

### Evidence (hypothesis tested — mechanism corrected)

Milestone 54 suspected the extractor merged nested `<p>`s inside
`<blockquote>` letters into mega-paragraphs. Investigation against the
pinned archives shows that mechanism is **wrong**; the current extractor
is correct:

- `ParagraphExtractor` (`acquire_pride_and_prejudice.py:72`) flushes at
  every `</p>` and starts a fresh buffer at every `<p>`, at any nesting
  depth. Sibling `<p>`s inside `<blockquote>`, `<header>`, and
  `<footer>` are therefore separate paragraphs: a synthetic blockquote
  letter yields salutation / body / sign-off as three paragraphs.
- Ground-truth check (analysis re-derives segmentation from raw `<p>`
  spans and compares paragraph-for-paragraph):

  | source | current paragraphs | reference `<p>` spans | segmentation identical? |
  | --- | --- | --- | --- |
  | Pride and Prejudice | 2,043 | 2,043 | **yes — 0 dropped, 0 merged** |
  | Huckleberry Finn | 2,170 | 2,170 | **yes — 0 dropped, 0 merged** |

- The two >1,000-word paragraphs are **authentic single source `<p>`s**:
  Pride and Prejudice ch.35#4 (2,476 words — the body of Darcy's letter
  is one `<p>` in Standard Ebooks markup, with salutation and signature
  as separate `<p>`s around it) and ch.52#3 (1,787 words). Each contains
  exactly one source `<p>` span. Huckleberry Finn has none.
- The extractor also correctly ignores non-`<p>` text (chapter `<h2>`
  ordinals, `<title>`); a naive capture-everything variant was tested
  during investigation and correctly rejected — it injected a spurious
  “XXXV XXXV” heading paragraph per chapter.

So the Milestone 54 weakness stands only as a *statistical* observation
(long paragraphs exist and are genuine), not an extraction defect. The
committed Milestone 54 audit text (“nested blockquote letter merging”)
is a historical record and is not retro-edited; this section supersedes
its mechanism explanation. Long letter paragraphs pass the quality
filter trivially and, because splits are document(chapter)-level, cause
no leakage or segmentation harm today. A future preparation-time
windowing of >1,000-word paragraphs remains possible but is **not**
recommended here: it would change split-assignment granularity for two
paragraphs only, with no measured benefit.

**Proposed decision R2:** no extractor change. Keep the current
per-`<p>` extractor; close the Milestone 54 weakness as misdiagnosed
mechanism. (55A tests pin current-vs-ground-truth segmentation so any
future extractor change must re-prove equivalence.)

## 3. Short-dialogue filtering

### Evidence (implementation + measured losses)

Filter: `is_low_quality_document` (`prepare_dataset_v1.py:63-95`) —
reject if <80 chars, <15 words, >1% replacement chars, >2% non-printable,
<45% alpha, or (≥40 words) top word >35%. It operates per paragraph at
preparation; `prepare_dataset_v1.py` records reasons per rejection.
Measured on payload paragraphs (analysis imported the real function):

| | PP | Huck |
| --- | --- | --- |
| paragraphs / accepted today | 2,043 / 1,652 | 2,170 / 1,345 |
| rejected: too_short_chars | 373 | 806 |
| rejected: too_short_words | 15 | 12 |
| rejected: high_non_printable | 3 | 6 |
| rejected: other | 0 | 1 (repetition) |
| rejected starting with a quote | 328 (83.9%) | 681 (82.5%) |
| rejected mean words / <5 words | 9.1 / 73 | 8.1 / 223 |
| rejected normalized-unique | 388/391 | 782/825 |

**What is lost:** overwhelmingly dialogue — short questions, answers,
exclamations, dialect turns (“Who dah?”, “Here’s Huck Finn…”), and
narration beats (“Mr. Bennet made no answer.”). For a paragraph-level
pretraining corpus most fragments carry little standalone signal, which
is why the filter exists; but at 38% of Huck Finn it systematically
strips the conversational register (turn-taking, question forms, dialect
particles, punctuation of speech) — precisely the material a future
chat-style model or SFT corpus would need, and a bias toward long
narration paragraphs. 782 of Huck's 825 rejected paragraphs are unique
texts, so this is genuine content loss, not duplicate trimming.

### Alternatives simulated (analysis only; thresholds otherwise unchanged)

| variant | PP effect | Huck effect | assessment |
| --- | --- | --- | --- |
| **A. Relax thresholds** (≥30 chars, ≥5 words) | +290 paras kept | +481 paras kept | Recovers many fragments, but also “No.”-class trivialities; repetition/noise risk; weakens a control bluntly. **Not recommended as a blanket change.** |
| **B. Merge-adjacent grouping** (within chapter, accumulate paragraphs until the group passes the *current* filter) | 1,721 groups; 2,040/2,043 paras recovered (121,478/121,497 words) | 1,531 groups; 2,166/2,170 paras recovered (110,013/110,034 words) | Preserves every existing threshold; short turns survive **in context**; changes paragraph segmentation (a preparation-level decision, documented and reversible in future generations). **Recommended (R3).** |
| **C. Dialogue-retain rule** (keep quote-starting short paras if unique) | would retain most of 328 | most of 681 | Targeted but ad-hoc (quote char varies by edition; fragments still standalone). Inferior to B; listed for completeness. |
| Status quo | loses 391 paras | loses 825 paras | Clean, but biases corpus away from dialogue; §3 evidence above. |

Variant B caveat: grouping merges speaker turns and narration into
training paragraphs — acceptable for pretraining text (paragraphs are
already editorial units), but it must be an explicit, tested preparation
option, not a silent filter tweak. (No interaction with §2: extraction
already yields per-`<p>` paragraphs, and authentic long letter
paragraphs pass the filter without grouping.)

**Proposed decision R3:** adopt merge-adjacent grouping as a documented
preparation variant for future generations; keep current thresholds
unchanged; do **not** adopt blanket relaxation (A) or ad-hoc dialogue
retention (C).

## 4. Cross-cutting effects

- **Hashes/pins:** R1 touches 58/61 PP and 42/43 Huck payload files and
  therefore implies new corpus generations (`v2`) with full re-review,
  re-pin, two-build comparison, and a Milestone-54 audit re-run. R2
  changes nothing (no extractor change). R3 changes prepared paragraph
  segmentation only. Existing generations stay valid and untouched.
- **Tokenizer (future, not fitted here):** R1 saves ~1.4–1.9% tokens on
  joiner-bearing paragraphs under the legacy 512 tokenizer. No
  vocabulary decision is made or implied.
- **Evaluation independence:** unaffected — Frankenstein quarantine and
  the frozen suite are untouched by all three proposals; any v2
  generation must re-run the overlap screens (CI tests already enforce
  the patterns).

## 5. Decisions requested (human approval)

| # | proposal | needs approval for |
| --- | --- | --- |
| R1 | Context-aware U+2060 removal at extraction (future generations) | 55B implementation + v2 regeneration of affected sources |
| R2 | No extractor change — close blockquote weakness as misdiagnosed | acknowledgment only; no implementation |
| R3 | Merge-adjacent grouping in preparation (thresholds unchanged) | 55B implementation as documented option, default-off until v2 approval |

Alternatives considered and **not** recommended: retain-everything
(status quo for R1), blanket joiner removal, blanket threshold
relaxation (A), dialogue-only retention (C), and a replacement
capture-everything extractor for §2 (tested during investigation;
injects heading fragments). Approving any subset is fine — R1 and R3
are adoptable independently.

## 6. Test cases required for 55B (when approved)

Unit: joiner contexts (before em dash / alphanumeric `⸺⁠shire` / space /
end-of-text); extractor regression — current extractor output equals
ground-truth `<p>`-span segmentation on synthetic blockquote letters and
on the pinned archives (salutation/body/sign-off separate, headings
ignored, order preserved; pinned by 55A tests); merge-adjacent
grouping (chapter-boundary reset, tail-drop accounting, group passes
current filter); filter-regression (current thresholds byte-identical
decisions on v1 paragraphs).
Integration: v2 generations pin byte-identically (archive→payloads),
registers approved by named reviewer, two-build compare `match`,
Milestone-54 audit re-run with deltas explained, eval-overlap screens
still zero, existing v1 artifact/tamper tests unchanged and green.
Corpus-level: paragraph/word/token counts vs §1–§3 predictions within
rounding; no paragraph >1,000 words unless a single source `<p>` truly
contains it.

## 7. Reproduction

```bash
python loelm/v1/analyze_data_quality.py \
  --pride-archive <pinned Pride and Prejudice zip> \
  --huck-archive <pinned Huckleberry Finn zip>
# archives: codeload zips of standardebooks/jane-austen_pride-and-prejudice@91ffbebc…
# and standardebooks/mark-twain_the-adventures-of-huckleberry-finn@bc5d473a…
# (SHA-256 verified in-script against the acquisition pins)
```

Scope confirmations: no new training data added; no payload/manifest/
register/evidence modified; frozen evaluation and fixture untouched; no
tokenizer fitted; no training; protected checkpoints unchanged.
