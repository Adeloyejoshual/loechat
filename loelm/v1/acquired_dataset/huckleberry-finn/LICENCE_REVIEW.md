# Huckleberry Finn corpus — human licence & permitted-use review

Human review record for the second acquired corpus (Standard Ebooks
*The Adventures of Huckleberry Finn*), following the same procedure as
`../LICENCE_REVIEW.md` for Pride and Prejudice. Project review record,
**not legal advice**. No training has been started from this corpus.

## Source identification (exact)

| item | value |
| --- | --- |
| Work | *The Adventures of Huckleberry Finn* by Mark Twain (1835–1910), first published 1884 (per colophon; UK/Canada edition, US edition February 1885) |
| Edition | Standard Ebooks edition (volunteer production; see colophon) |
| Repository | `standardebooks/mark-twain_the-adventures-of-huckleberry-finn` |
| Pinned commit | `bc5d473a5c0b7191279372c6ea87ed1a4501389c` |
| Archive | `https://codeload.github.com/standardebooks/mark-twain_the-adventures-of-huckleberry-finn/zip/bc5d473a5c0b7191279372c6ea87ed1a4501389c` |
| Archive SHA-256 | `7f070b767469cdfce61d331e095c985cfc3a6f3644d14687f740715325541a42` |
| Acquisition script | `loelm/v1/acquire_standard_ebooks.py` (generic; verifies both hashes fail-closed, register pending unless reviewer supplied) |
| Documents | 43 chapters (`chapter-01.txt` … `chapter-43.txt`), IDs `standardebooks:huckleberry-finn:chapter-NN` |
| Extraction | identical rule to Pride and Prejudice (`<p>` text, entities decoded, whitespace collapsed, blank-line joined, UTF-8; front matter/headings/colophon/cover excluded) |
| Payload totals | 2,170 paragraphs, 110,034 words, 581,669 bytes (pre-filter) |

## Evidence retained (byte-for-byte from the pinned archive)

| file | SHA-256 | proves |
| --- | --- | --- |
| `evidence/LICENSE.md` | `d43a48ec63e94be9703699b5725bf301d8890c72f3b2038142a55b834837fb19` | Upstream licence statement (same text as the Pride and Prejudice acquisition) |
| `evidence/colophon.xhtml` | `fb9193d02d9ac6e7754960c8ef0c87ee97251ebdd1cdace8f6582a5b93da391e` | Provenance chain (below) |

This repository contains no `production-notes.md`; that absence is itself
recorded here rather than silently assumed. Upstream `LICENSE.md` again
states the source text/artwork are believed to be in the US public domain
(with the check-local-laws caveat for outside the US) and that the
ebook creators/contributors dedicate their contributions worldwide under
CC0 1.0. Provenance (colophon): published 1884 by Mark Twain; Standard
Ebooks edition produced by Alex Cabal, based on a 2006 transcription by
David Widger for Project Gutenberg and Internet Archive scans.

## Human permitted-use analysis

**Underlying text (Twain, d. 1910).** Life+70 terms expired in 1980;
life+100 terms expired in 2010. The text is public domain in every
life-based term regime. The period dialect orthography (rendered speech
of several regional/ethnic varieties, including the novel's historically
dated language) is Twain's own published text, retained without
alteration beyond the extraction rule; suitability of dialect-heavy
spelling for LoeLM's simple-English goals is a corpus-design judgement,
recorded here, not a permission issue.

**Edition layer.** Dedicated under CC0 1.0 by its contributors (evidence
above), as for Pride and Prejudice.

**Permitted uses (review conclusion):** identical scope — copy, store,
modify for preparation, prepare datasets, intended future training use,
redistribute with attribution retained in metadata. No ShareAlike or
non-commercial condition attaches.

**Restrictions/limits:** Standard Ebooks name/colophon and cover/typeface
artwork are not granted for branding reuse (colophon retained as evidence
only; cover excluded; payloads are chapter paragraphs only). Attribution
to Twain, the Gutenberg transcription, and Standard Ebooks is retained in
metadata. This review covers this work/edition/commit only. Not legal advice.

## Reviewer record

Reviewed by **Adeloye Joshua Damilare** (repository owner), 2027-01-01,
recorded on all 43 register entries (`review:standardebooks-huckleberry-finn/R-0001`…`R-0043`)
and confirmed by merging the change that introduces this corpus. The
acquisition script defaults to `pending`; approval was recorded only with
the reviewer/date supplied explicitly. Decision: **approved for pinned
acquisition and dataset preparation** — not a training decision.

## Contrast with the existing corpus (why this source)

Different author (American humourist vs British novelist), genre
(first-person vernacular adventure/satire vs third-person romance of
manners), register (dialect dialogue vs formal narration), narrator,
subject matter, and century of composition. Expansion is recorded here so
a future training-corpus decision can weigh coverage rather than assume
one novel suffices.

## Quality / suitability screen (does not decide training)

Builder outcome (schema-4, leakage passed): 825 of 2,170 paragraphs were
filtered by existing quality rules (predominantly short dialogue lines);
accepted train 1,147 paragraphs / 37 chapters, validation 104 / 3, test
94 / 3. Evaluation separation: 0 exact/normalized paragraph overlap with
the 420 frozen evaluation strings (max token-Jaccard 0.50 on one short
pair, as with Pride and Prejudice) — with the standing caveat that
string/token screens do not establish semantic/source independence.

## Rebuild evidence

Manifest SHA-256 `bebfa97221bb73cc22eac73c1954f35dbab0743d5171ca8f9fbb648a4701c7d2`;
register SHA-256 `8847174e5262a3c8fba1d4279756870a60d2dc56dc0ed726df50e3559bf6afb3`
(also in `source_manifest.pin.json`). Two clean builds: verdict **`match`**
(`rebuild_report.json`), protected checkpoints verified unchanged.

| split | paragraphs | source documents | bytes | SHA-256 |
| --- | --- | --- | --- | --- |
| train | 1,147 | 37 | 468,728 | `74372ee8c3798eda11195372dc9044e54f0bf9123d7dfd3d4b910d21afdf34a8` |
| validation | 104 | 3 | 36,382 | `46de7080c14c1f6e8c86d439ef1645a72a072a49aa5adb5a91fdc360970c2b8d` |
| test | 94 | 3 | 35,321 | `1e241972dcc5d72c804ec1839c1230c8601308e1e2d3b16ff357363a4ba7407c` |
