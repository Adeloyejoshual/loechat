# Small pinned first-party English dataset (LoeLM V1)

A minimal, permission-verified, independently reproducible English dataset
for the LoeLM V1 dataset-acquisition milestone. It exists to prove the
acquisition → register → pinned manifest → split → rebuild-compare chain
end-to-end on a small corpus. It is **not** a training run and is far too
small to train on meaningfully.

| File | Purpose |
| --- | --- |
| `payloads/*.txt` | 20 first-party source documents (one `document_id` each) |
| `permission_register.csv` | Human permission register: source identity, exact document version, licence/permission basis, evidence location, reviewer, date, verification status |
| `PERMISSION_BASIS.md` | Evidence record referenced by every register entry |
| `REVIEW_RECORD.md` | Human review & verification record: per-source evidence review, independent pins, two-build rebuild verdict, quality/English/evaluation-separation screen, and explicit non-conclusions (reproducible ≠ training-ready) |
| `source_manifest.csv` | Canonical pinned source manifest (generated; see below) |
| `source_manifest.pin.json` | Pin record: manifest + register SHA-256, document IDs, skipped unapproved (none) |
| `rebuild_report.json` | Independent rebuild comparison from two clean-directory builds (verdict `match`, protected checkpoints verified) |

Pins:

- manifest SHA-256: `d9976c559575e743cca6275924c1484e5af642881f03105a27c5b51a3b481b0b`
- register SHA-256: `1d8d3f11ee99ebae2ddc73a2172d32dd7096aeca50169f13edb37078b4368990`
- train split SHA-256: `e950134b6612ea87706418a6e93ba0ff7a3ad2b921790e1122ba568cbed86a3c` (16 documents, 32 paragraphs)
- validation split SHA-256: `cfeb20a99ca16760ad2ea1e087c285328e017d4b0dffa4fea2dba0dffb5f7418` (2 documents, 4 paragraphs)
- test split SHA-256: `2b252c92d8d4ad41d292ae29b17eec6587d19a971fe68b1b4bbb096361572080` (2 documents, 4 paragraphs)

Regenerate the manifest only through the pin tool (it refuses corrupt
payloads and unapproved entries):

```bash
python loelm/v1/reproducible_build.py pin \
  --register loelm/v1/pinned_dataset/permission_register.csv \
  --payload-dir loelm/v1/pinned_dataset/payloads \
  --output loelm/v1/pinned_dataset/source_manifest.csv \
  --pin-output loelm/v1/pinned_dataset/source_manifest.pin.json
```

Rebuild and compare using [`../REPRODUCIBILITY.md`](../REPRODUCIBILITY.md).
Audit background: [`../DATASET_REPRODUCIBILITY_AUDIT.md`](../DATASET_REPRODUCIBILITY_AUDIT.md).

CI re-verifies these committed artifacts end-to-end on every run
(`PinnedDatasetArtifactTests` in `../test_reproducibility.py`): pin hashes
against the committed bytes, byte-identical pin regeneration, every
register entry approved with existing evidence, payload/English/evaluation
screens, and two clean rebuilds compared against `rebuild_report.json`.
That proves the artifacts are reproducible — it does not prove training
readiness or legal sufficiency beyond the recorded first-party permission.
See [`REVIEW_RECORD.md`](REVIEW_RECORD.md) for the review record and limits.
