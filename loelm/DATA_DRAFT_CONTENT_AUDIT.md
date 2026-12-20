# OpenStax text-only draft: content-quality audit

**Result: not ready for a candidate manifest or training.** This audit inspects the current review-only draft at `data/experimental_candidates/openstax_ccby_text_draft/` against the 12 exact pinned CNXML inputs. Hash matches establish identity, not content quality, completeness, or rights clearance.

## Extraction method and scope

The draft currently keeps chapter/section/example titles and paragraph text in source order, while excluding `figure`, `media`, `image`, `table`, `caption`, `footnote`, `subfigure`, `audio`, `video`, and `object` subtrees. Exact order comparison passed for all 12 outputs: all 299 retained title nodes and 2,063 eligible paragraph nodes match the selected source text in document order. Known image-credit text in captions/figures and citations in footnotes are absent from the draft.

The filter is deliberately conservative for visual assets, but it is lossy. It does not prove that no third-party prose or quoted material remains; source XML does not identify every sentence's authorship. A human content/rights review is still needed.

## Findings

### Equations and worked examples — FAIL

- The nine instructional modules contain **225 standalone CNXML `<equation>` nodes**. The current extractor only emits titles and paragraphs, so **all 225 equations are omitted**.
- There are **82 worked-example blocks** in the instructional modules; **64 contain one or more omitted equation nodes**. Their problem statements and explanatory paragraphs remain, but symbolic steps/results are missing. For example, the `Complex Numbers` draft says “Add 3−4i and 2+5i” and keeps explanatory text, but omits the standalone equation/result for the addition.
- Superscripts and fractions represented by standalone MathML/equation blocks therefore do not survive in the current draft. Inline mathematical notation in paragraph text is retained as plain text, but can be ambiguous (for example, exponents flattened into spaced digits).

### Tables and visual references — FAIL

- **31 tables** are omitted. Thirteen links explicitly target those tables; additional text refers to omitted figures/graphs.
- The files contain **103 internal references to excluded figures** and 13 to excluded tables. **51 visible phrases** are left dangling, such as “as shown in .”
- Omitting tables damages examples/explanations that depend on their values or summaries. The current output should not be used as training text without either rights-cleared textual table conversion or carefully reviewed edits to remove/rewrite dependent passages.

### Paragraphs, headings, and order — PASS for retained text only

The extracted title/paragraph sequence matches the source traversal order across all 12 files. This does not compensate for the missing equations, tables, and figures; the resulting narrative still contains incomplete examples and dangling references.

### Source completeness and review-record alignment — BLOCKED

- `m49334`, `m49369`, and `m49402` are intro/splash-only pinned modules with no sections, worked examples, or exercises. The submitted review notes also describe several other supplied XML files as incomplete (`m49347`, `m49349`, `m49351`, `m49352`, `m49353`, `m49402`). Do not silently treat these as complete chapters.
- Two review-note/content mismatches were found:
  - The `m49353` supplied review note refers to a wording issue about one-to-one functions. The pinned `m49353` text is about modeling using variation; “one-to-one” appears in `m49352`, not `m49353`.
  - The `m49402` supplied review note describes direct/inverse/joint variation and four `03_09` figures. The pinned `m49402` payload is an introduction to further trigonometry applications with one splash figure; direct/inverse/joint variation appears in `m49353`.
- These decisions are preserved as submitted, but those notes cannot be treated as reviews of the corresponding pinned content until their mapping is clarified. This audit does not reassign the reviews or change any rights status.

### Third-party material screen — PARTIAL, not clearance

The filtered text contains none of the explicit figure credits identified in the source (including the Flickr photographer names) and no retained footnote URLs. This confirms the listed visual/citation nodes were omitted. It does **not** establish that all third-party prose, quotations, or excerpts have been detected, nor does removing visual material independently establish rights in the remaining text.

## Per-module extraction diagnostics

| ID | Sections | Examples | Equations omitted | Tables omitted | Table links left unresolved | Review/completeness flag |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `m49334` | 0 | 0 | 0 | 0 | 0 | Intro/splash only |
| `m49335` | 16 | 10 | 23 | 1 | 1 | Equation/table loss |
| `m49337` | 16 | 10 | 37 | 7 | 1 | Equation/table loss |
| `m49346` | 17 | 12 | 24 | 6 | 3 | Equation/table loss |
| `m49347` | 17 | 11 | 18 | 2 | 2 | Review notes say supplied XML incomplete |
| `m49348` | 12 | 6 | 14 | 1 | 0 | Equation loss; image/third-party review pending |
| `m49349` | 17 | 9 | 31 | 1 | 1 | Review notes say supplied XML incomplete |
| `m49351` | 21 | 12 | 38 | 10 | 3 | Review notes say supplied XML incomplete |
| `m49352` | 14 | 8 | 27 | 0 | 0 | Review notes say supplied XML incomplete |
| `m49353` | 23 | 4 | 13 | 3 | 2 | Review-note mapping mismatch; incomplete flag |
| `m49369` | 0 | 0 | 0 | 0 | 0 | Intro/splash only |
| `m49402` | 0 | 0 | 0 | 0 | 0 | Intro/splash only; review-note mapping mismatch |

## Follow-up: math-aware review candidate v10

The separate review-only output at `data/review/openstax_math_aware_draft_v10/` supersedes the old draft for extraction review only; it does not change the findings above about the text-only draft. Its manifest reports 225/225 standalone equations rendered, 30/31 tables rendered, one table explicitly excluded, zero unaccounted equations/tables, 82 worked examples, and no unknown MathML/CNXML tags. The focused extractor suite passed 7/7 tests. The v10 manifest remains `training_ready: false` with rights status `pending-human-review`.

`Table_03_03_04` in module `m49346` is explicitly omitted because its subtree includes image/media elements. **Disposition for this candidate: retain the exclusion.** No reviewer has verified that its text is independently usable without the excluded media, so it must not be reintroduced into v10 or a later candidate on the basis of extraction alone. This is a conservative content-handling decision, not a finding that the remaining chapter is rights-cleared. Existing module-level rights conditions, third-party exclusions, review mismatches, and incomplete-source flags remain in force.

The active candidate manifest remains header-only. Re-running `python -m loelm.validate_english_manifest --manifest loelm/data_sources_en_candidate.csv` fails closed with “Manifest has no document records; do not start training.” No records are eligible to enter a candidate manifest until source eligibility, rights/attribution review, and the human table disposition are documented. This follow-up does not authorize training or change any protected asset.

## Decision and next gate

- Keep the current 12-file draft as a **review-only artifact**; do not place it in the active candidate manifest or pass it to training.
- No module currently passes both the technical-content gate and the pending rights/attribution gate. Therefore no separate candidate manifest has been created.
- A revised extraction needs a tested, human-reviewed MathML-to-text representation; reviewed table handling; removal or repair of dangling visual references; a completeness decision for each pinned module; and corrected review-to-source mapping for `m49353`/`m49402`.
- Preserve the active candidate manifest as header-only, evaluation-data separation, and all existing checkpoints.
