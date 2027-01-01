# Acquired corpus — human licence & permitted-use review

Human review record for the independently evidenced corpus in this
directory (Standard Ebooks *Pride and Prejudice*). This is the record the
permission register's entries point to (via `evidence/LICENSE.md`) for the
permitted-use analysis. It is a project review record, **not legal advice**.
No training has been started from this corpus; permission, reproducibility,
and training suitability are separate decisions, and only the first two are
established here.

## Source identification (exact)

| item | value |
| --- | --- |
| Work | *Pride and Prejudice* by Jane Austen (1775–1817), first published 1813 |
| Edition | Standard Ebooks edition (volunteer production; see colophon) |
| Repository | `standardebooks/jane-austen_pride-and-prejudice` |
| Pinned commit | `91ffbebc833e7e4d06730afbb81a6024dc92e7cc` |
| Archive | `https://codeload.github.com/standardebooks/jane-austen_pride-and-prejudice/zip/91ffbebc833e7e4d06730afbb81a6024dc92e7cc` |
| Archive SHA-256 | `4960ccb39fe118511108f44a64577b467736f7cc1698f61e6f8e84a1601f05c2` |
| Acquisition script | `loelm/v1/acquire_pride_and_prejudice.py` (verifies both hashes, fails closed) |
| Documents | 61 chapters (`chapter-01.txt` … `chapter-61.txt`), IDs `standardebooks:pride-and-prejudice:chapter-NN` |
| Extraction | `<p>` text of `src/epub/text/chapter-N.xhtml` (entities decoded, whitespace collapsed), paragraphs joined by blank lines + trailing newline, UTF-8. Headings, titlepage, colophon, TOC, cover, and CSS are **not** payloads. |
| Payload totals | 2,043 paragraphs, 121,497 words, 694,232 bytes (pre-filter) |

## Evidence retained (byte-for-byte from the pinned archive)

| file | SHA-256 | proves |
| --- | --- | --- |
| `evidence/LICENSE.md` | `d43a48ec63e94be9703699b5725bf301d8890c72f3b2038142a55b834837fb19` | Upstream licence statement (quoted below) |
| `evidence/colophon.xhtml` | `a12aab7a502e6b6b4b3758864625e0840274e435aeb02e5b5d6f1513b15fb474` | Provenance chain (below) |
| `evidence/production-notes.md` | `4e39dbeff62c9cbcbc4184652c5e935924a2e7070c29f0a3c0a8b37172b9c661` | Editorial modifications disclosure |

Upstream `LICENSE.md` states:

> The source text and artwork in this ebook are believed to be in the
> United States public domain; that is, they are believed to be free of
> copyright restrictions in the United States. They may still be copyrighted
> in other countries, so users located outside of the United States must check
> their local laws before using this ebook. The creators of, and contributors
> to, this ebook dedicate their contributions to the worldwide public domain
> via the terms in the CC0 1.0 Universal Public Domain Dedication.

Provenance (colophon): published 1813 by Jane Austen; this ebook produced
for Standard Ebooks by Alex Cabal and Alina Pyzowski, based on a 2013
transcription by Greg Weeks, Jon Hurst, and Mary Meehan with Distributed
Proofreaders for Project Gutenberg, and on HathiTrust scans. Production
notes disclose the edition removes period-dashes and many commas “to make
the reading smoother” — i.e., the extracted text includes the edition's
editorial layer, which is exactly the layer its contributors dedicate
under CC0.

## Human permitted-use analysis

**Underlying text (Austen, d. 1817, publ. 1813).** Copyright terms that run
from the author's death (life+70 in Nigeria — Copyright Act 2022 — the UK,
EU, Canada, and many other jurisdictions; life+100 in a small number of
others) expired in 1887 and 1917 respectively. The work is therefore
public domain in every life-based term regime, not merely the United
States; upstream's “believed … check local laws” caution is retained above
verbatim, but the term arithmetic does not depend on any one country's
registry. Nothing in the chapter paragraphs is a later author's creative
contribution (letters/dialogue are Austen's own).

**Edition layer (transcription cleanup, markup, editorial smoothing).**
Dedicated by its creators/contributors to the worldwide public domain
under CC0 1.0 (evidence above). CC0 imposes no conditions; attribution is
retained voluntarily in our metadata.

**Permitted uses for this project (review conclusion):** copying and
storing the archive and extracted texts; modifying them by extraction,
splitting, cleaning, and reformatting for dataset preparation; preparing
datasets (manifests, registers, splits, pins); the intended future model
training use; and redistributing the prepared dataset/texts. No
ShareAlike or non-commercial restriction attaches (contrast a CC BY-SA
source, which would have required redistribution of adaptations under the
same licence).

**Restrictions and limits recorded:**

- Standard Ebooks' name/colophon and cover/typeface artwork are **not**
  licensed by the above for reuse as our own branding; the colophon is
  retained only as evidence, the cover is not included at all, and no
  payload is anything but Austen chapter paragraphs.
- Attribution is retained in register/manifest metadata (Austen;
  Standard Ebooks edition; Distributed Proofreaders transcription) as a
  matter of record and moral-rights prudence in jurisdictions recognising
  attribution/integrity rights, even though the terms applied require none.
- This analysis covers *this* work/edition/commit only. Another Standard
  Ebooks title (different author death year, translators, introductions)
  needs its own review — several include later copyrighted contributions.
- This record is the project's human analysis, not legal advice and not a
  court determination.

## Reviewer record

- Reviewed by: **Adeloye Joshua Damilare** (repository owner), 2027-01-01,
  recorded on all 61 register entries (`review_ref` R-0001…R-0061) and
  confirmed by merging the change that introduces this corpus. The
  acquisition script writes `pending` entries by default and records
  approval only when a reviewer and date are supplied explicitly; no code
  derived approval from the licence label.
- Decision: **approved for pinned acquisition and dataset preparation as
  recorded here.** This is not a training decision.

## Quality / suitability screen (does not decide training)

Builder outcome (schema-4 report, leakage passed): of 2,043 paragraphs,
391 were filtered by the existing quality rules (mostly dialogue lines
under 80 characters / 15 words; 3 for high non-printable ratio in this
extraction's word-joiner characters). Accepted: train 1,443 paragraphs /
54 chapters, validation 187 / 6, test 22 / 1. Text is 19th-century British
English prose (contemporary spellings and curly punctuation retained;
0.77% non-ASCII characters). Whether that register suits LoeLM-V1 training
is a separate, later judgement — this milestone establishes only that the
bytes are exactly identified, permission-evidenced, pinned, and
reproducible.

Evaluation separation: 0 of 2,043 payload paragraphs exactly/normalized
matches any of the 420 evaluation strings. Token screen for context: max
pairwise Jaccard 0.50, between one short dialogue paragraph and the short
greeting “Hey, what can you do?” (tiny token sets inflate the ratio; 10 of
858,060 pairs ≥0.30). As with the fixture, string/token screens do **not**
establish freedom from semantic or source-level contamination.

## Rebuild evidence

Manifest SHA-256 `bd3008e9ccf66a0f921d4c57ac9bc1e71c70b5d7ba98ab1b71a6281117e401e0`;
register SHA-256 `e452c0bd1c3933e9cd03fdbdd30683fb5cbab17955ea9a982f4ac28bd407524e`
(recorded in `source_manifest.pin.json` and here, outside both files).
Two clean builds compared: verdict **`match`** (`rebuild_report.json`),
protected checkpoints verified unchanged.

| split | paragraphs | source documents | bytes | SHA-256 |
| --- | --- | --- | --- | --- |
| train | 1,443 | 54 | 595,366 | `130a11926b07da06415092b8a31398eac42c4846b0ba08335b0a0b9b153b4d9c` |
| validation | 187 | 6 | 64,384 | `20864672318a4e60bb3db174b152eb4baa277b9c13aafcc6873de3162eeb1586` |
| test | 22 | 1 | 12,553 | `28eb0ea6e31649f84f2398f4e79bdd9337292e15ccd2f216a4a37790c4a30fcf` |

The 20-document first-party fixture in `../pinned_dataset/` remains a
controls fixture only and is not counted as training data; this corpus is
the first independently evidenced acquisition beyond it.
