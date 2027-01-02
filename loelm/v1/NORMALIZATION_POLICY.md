# Normalization Policy — U+2060 Word Joiner (R1, DEFERRED)

**Policy ID:** `u2060-context-aware-v1`
**Version:** 1 (2027-01-02, Milestone 55B)
**Status: DEFERRED — designed only.** No corpus data has been normalized,
no pinned payload has been rewritten, and no pipeline path applies this
policy. Implementation `loelm/v1/normalization_policy.py` is pure,
unwired functions plus tests; importing it changes nothing.

Evidence base: Milestone 55A investigation
(`DATA_QUALITY_REMEDIATION_DESIGN.md` §1, `data_quality_analysis_55a.json`),
re-measured against the pinned Standard Ebooks archives.

## 1. Rule (normative)

For each U+2060 WORD JOINER character in the text:

- **Preserve** it if the immediately following character is alphanumeric
  (`str.isalnum()` is true) — an intra-word break guard.
- **Remove** it otherwise (following character is punctuation, whitespace,
  another non-alphanumeric, or end-of-text).

No other character is added, removed, replaced, or reordered. The
transform is idempotent: applying it twice equals applying it once.

Worked examples:

| input | output | disposition |
| --- | --- | --- |
| `sister⁠—Elizabeth` | `sister—Elizabeth` | removed (before em dash) |
| `⸺⁠shire` | `⸺⁠shire` | **preserved** (before `s`) |
| `word⁠ ` (trailing space) | `word ` | removed (before space) |
| `end⁠` (end of text) | `end` | removed (no following char) |

## 2. Measured inventory on current pinned payloads (for planning only)

| source | total joiners | removed by policy | preserved intra-word |
| --- | --- | --- | --- |
| Pride and Prejudice | 520 | 508 | **12** (all `⸺⁠shire`) |
| Huckleberry Finn | 984 | 984 | 0 |

The 12 preserved cases are Austen's redacted regiment name (“⸺⁠shire”):
the joiner prevents a line break between the long dash and the suffix.
The policy exists in this form precisely so those cases survive any
future normalization untouched.

Expected effects (55A measurements, legacy 512 tokenizer, analysis only):
−1,524 PP tokens (−1.40%) and −2,952 Huck tokens (−1.93%) on
joiner-bearing paragraphs; 3 PP + 6 Huck paragraphs currently rejected
solely for `high_non_printable_ratio` would pass the unchanged filter.

## 3. Application requirements (when/if ever approved)

1. **Future generations only, at extraction time.** The policy applies
   while extracting paragraphs from newly acquired pinned archives. It is
   never applied to the existing pinned payloads in place, and never
   silently at preparation time.
2. **Originals preserved.** Current payloads, manifests, pins, registers,
   and licence evidence stay byte-identical forever. Normalized output is
   a new generation in its own directory with its own manifest, canonical
   hashes, and pin file recorded outside the generation.
3. **Fresh permission binding.** New payload hashes require new approved
   permission-register entries bound to the exact new `document_id` +
   `content_sha256`, reviewed by a named human (the register pin is
   recorded independently, before build, per standing procedure).
4. **Reproducibility verification.** Two independent builds must compare
   `match`; the Milestone 54 corpus-quality audit must be re-run on the
   new generation with deltas explained; frozen-eval and independent-eval
   overlap screens must remain zero.
5. **Policy versioning.** Any change to the rule above bumps the policy
   version (`u2060-context-aware-v2`, …) with a dated changelog here;
   generations record the exact policy ID they were built under.

## 4. Non-goals

- No normalization of existing corpus data in Milestone 55B (deferred).
- No change to the extractor, quality filter, or preparation pipeline.
- No tokenizer fitting or training; the token figures above are
  measurements under an existing legacy tokenizer, not a vocabulary
  decision.
- No acquisition of new sources under this policy milestone.

## 5. Decisions needed before any implementation

- Human approval to normalize at all (R1 was deferred, not rejected).
- Approval of a new corpus generation (`v2`) and its review/pin process.
- Confirmation that preserved intra-word joiners (the 12 cases) remain
  acceptable in training text, or direction to remove them too (which
  would be policy v2, blanket removal).
