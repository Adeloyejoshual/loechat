# Independent evaluation set — Frankenstein (eval-only)

Small evaluation set whose source is deliberately disjoint from every
training corpus. **Quarantine: this source (Mary Shelley's
*Frankenstein*) must never be added to a training manifest or register;
if it ever is, this set is void and must be replaced.** CI enforces the
quarantine mechanically (no training artifact references the source; zero
exact overlap with all training payloads).

| File | Purpose |
| --- | --- |
| `EVALUATION_DESIGN.md` | Design, independence argument and its limits, tasks, licence summary, adoption caveats |
| `eval_texts.jsonl` | 40 held-out paragraphs for perplexity-style scoring |
| `eval_continuations.jsonl` | 53 prompt→target continuation items (first sentence → remainder) |
| `evidence/` | Upstream `LICENSE.md` + colophon retained byte-for-byte from the pinned commit |
| `provenance.json` | Pinned repo/commit/archive + licence hashes, selection rules, per-chapter counts, item counts |

Build/regenerate only via
[`../build_independent_evaluation.py`](../build_independent_evaluation.py)
(hash-verified against the pinned archive; deterministic selection).
This set complements the frozen suite in `loelm/evaluation/` (untouched)
and does not replace it. No model has been scored on this set yet.
