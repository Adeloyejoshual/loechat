# Acquired corpus — Huckleberry Finn (Standard Ebooks, pinned)

Second independently evidenced corpus (corpus expansion): Mark Twain's
*The Adventures of Huckleberry Finn* (1884/85) in the Standard Ebooks
edition at pinned commit `bc5d473a5c0b7191279372c6ea87ed1a4501389c`,
acquired by [`../../acquire_standard_ebooks.py`](../../acquire_standard_ebooks.py).
American first-person vernacular adventure/satire — deliberately unlike
the Pride and Prejudice corpus one directory up (different author, genre,
register, subject). Each source keeps its own evidence, register, pins,
and rebuild report; no combined training corpus is created in this
milestone, and no training has been run from either source.

| File | Purpose |
| --- | --- |
| `payloads/chapter-01.txt` … `chapter-43.txt` | Extracted chapter texts (same rule as Pride and Prejudice) |
| `evidence/LICENSE.md`, `evidence/colophon.xhtml` | Upstream evidence retained byte-for-byte (this repo has no production-notes file — recorded in the review) |
| `LICENCE_REVIEW.md` | Human permitted-use review (Twain d. 1910 → life+70/100 expired; CC0 edition layer), contrast rationale, screen results |
| `permission_register.csv` | 43 approved entries (Adeloye Joshua Damilare, 2027-01-01) |
| `source_manifest.csv` + `source_manifest.pin.json` | Canonical pinned manifest + pin record |
| `rebuild_report.json` | Two-clean-build comparison (`match`, protected checkpoints verified) |

Pins: manifest `bebfa97221bb73cc22eac73c1954f35dbab0743d5171ca8f9fbb648a4701c7d2`;
register `8847174e5262a3c8fba1d4279756870a60d2dc56dc0ed726df50e3559bf6afb3`;
archive `7f070b767469cdfce61d331e095c985cfc3a6f3644d14687f740715325541a42`.

Regenerate only via the generic acquisition script with the pinned
hashes above (see `LICENCE_REVIEW.md`), then pin/build-twice/compare as in
[`../../REPRODUCIBILITY.md`](../../REPRODUCIBILITY.md). CI re-verifies
these artifacts end-to-end. Permission-evidenced + reproducible is not a
training decision; dialect-heavy text suitability is a separate judgement.
