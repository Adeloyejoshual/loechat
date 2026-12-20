# LoeLM Training Pipeline Redesign v1 — implementation report

**Status: implemented and tested; no full training run started.** The only parameter updates in this work were tiny in-memory/unit-test sanity checks and existing one-step temporary test fixtures; they saved no persistent candidate checkpoint. The v2 and experimental-candidate checkpoint files remain unchanged, and the inference-service guard remains active.

## What changed

### Conversation format and assistant-only targets

- Added shared `conversation_format.py` formatting: a raw prompt becomes `User: …\nAssistant:`; an already formatted multi-turn transcript is preserved.
- Inference now uses that same wrapper, closing the previous training/evaluation-vs-HTTP prompt-format mismatch.
- The BPE tokenizer reserves `User:` and `Assistant:` as dedicated IDs, alongside PAD/BOS/EOS. In this measured vocabulary, the role IDs are 3 and 4; BOS/EOS/PAD are also distinct. Old BPE checkpoint loading remains compatible if those role IDs are absent.
- `finetune.encode_instruction` masks all user/history targets and scores only assistant response tokens **and the final EOS target**. It now rejects an answer that exceeds the available budget rather than silently truncating it and teaching EOS after a clipped answer. Context is trimmed only from the prompt suffix side, preserving the latest assistant boundary.

### Source-linked structured dataset and retained knowledge corpus

`build_assistant_dataset.py` is a fail-closed compiler. It validates the existing approved English manifest, requires every local source payload, verifies each payload against the manifest SHA-256, and reads only records with `split=train` and `rights_review_status=approved`. It does not access evaluation directories or manufacture answer text.

Current generated inventory (under ignored local `loelm/data/pipeline_redesign_v1/`):

- **21 verified manifest payloads retained individually** in `approved_source_documents.jsonl`, each with content hash, source ID/revision/URL/licence, permitted-use/attribution fields, and category. Coverage: education 5, general English 3, history/general knowledge 2, natural dialogue 1, question-answer 2, science/technology 8. Existing aggregate `candidate_training.txt`, `candidate_validation.txt`, frozen tests, and protected data were not modified.
- The initial audit found 1,167 Taskmaster assistant-turn candidates but rejected them from structured SFT after inspection: many replies assert real-world actions the model cannot perform (booking, ordering, searching), include incomplete/garbled turns, and are narrowly task-domain-specific. The source remains an approved record in the untouched raw candidate corpus and source-document archive; it is not present in the regenerated structured SFT rows. Its suitability for pretraining remains unresolved.
- Regenerated structured SFT set: **89 rows**—72 question-answer, 6 definition/explanation, and 11 first-party everyday-dialogue response turns. Sources are the first-party Basic English Seed and context-qualified Turing Way FAQ. Three malformed seed candidates (one `Examples:` line and two question-mark sentence fragments followed by `is ...`) and two unusable FAQ entries (a non-question anchor and an unresolved anchor-only response) are filtered. No answer text was invented.
- Deterministic grouped split: **76 training / 13 development** rows. Whole source conversation/record groups are kept together; exact normalized prompts are kept on one side. The independent 40-prompt reviewer set has zero normalized prompt overlap with either split.
- Per-row source provenance is retained. However, the development rows derive from source documents also present in the raw pretraining corpus, so this is **not an independent validation set** and cannot establish generalization.

The SFT set is structurally clean but contains only eight training conversation turns and three development conversation turns; 36/89 rows are project-specific Turing Way FAQ answers (17 reference project resources or navigation). Broader education, science, history, and general-English material remains in the approved source archive/raw corpus, not diverse conversational QA form. This pool is too small and narrow to substantiate a quality pilot.

### Tokenizer comparison

A **2,048-entry byte-level BPE** tokenizer was trained locally from the already approved candidate training corpus only (no checkpoint training). It contains explicit role markers and retains full byte coverage. The frozen candidate test text was read only for comparison; it was not used to fit the tokenizer.

| Text | UTF-8 / byte tokens | BPE tokens | BPE / bytes | Round-trip |
|---|---:|---:|---:|---|
| Approved candidate training corpus | 4,108,951 | 1,230,430 | 0.299 | exact |
| Read-only candidate test corpus | 541,146 | 169,926 | 0.314 | exact |

This is about **70.1% fewer positions** on train text and **68.6% fewer** on the held-out comparison text than byte IDs. Byte IDs and BPE both had 100% byte/text coverage; BPE had zero OOVs because it starts from the full byte alphabet. About 30.3% of whitespace words are one BPE token on training text and 31.5% on the held-out comparison text. BPE is selected for the redesigned run because it substantially improves context efficiency while retaining exact Unicode round-trips; the byte tokenizer remains unchanged for v2 compatibility.

### Context and CPU feasibility

The regenerated SFT set has 76 training rows (mean 65.3, p95 189, max 275 input positions) and 13 development rows (mean 68.2, p95 109, max 269) under this tokenizer/formatter. All fit within 576. The selected 576-position configuration remains feasible and matches the prior context probe, but the tiny SFT set—not context capacity—is the readiness limitation.

A controlled forward/backward feasibility probe (batch 4, 2 Transformer layers, embedding 64, 4 heads, BPE vocab 2,048, CPU, one pass, no optimizer step/checkpoint) measured:

| Context | Parameters | Forward+backward | Process high-water RSS |
|---:|---:|---:|---:|
| 128 | 239,360 | 0.037 s | 572 MB |
| 256 | 247,552 | 0.067 s | 594 MB |
| 512 | 263,936 | 0.156 s | 639 MB |
| 576 | 268,032 | 0.157 s | 649 MB |

The process baseline includes PyTorch/runtime overhead (roughly 0.57 GB); the 576-position probe adds about 77 MB over that baseline. These timings are a single CPU microbenchmark in this sandbox, not an epoch/full-run estimate, and will vary by machine. They show 576 is feasible for the present small 64-dimension/two-layer architecture on CPU; they do not establish production throughput.

## Training isolation and safeguards

- Added `train_redesigned_experimental.py`, an explicit opt-in *entry point only* for a future redesigned pretraining run. It validates exact existing corpus/manifest hashes, requires the measured tokenizer with role IDs and context >=512, refuses warm-starting from v2 because tokenizer/shape differ, and constrains any output to `loelm/experimental_runs/` with `experimental_only=true`, `production_approval=false`, and `deployment_authorized=false`.
- Added `--experimental-only` to the assistant fine-tuner. It requires a `.pt` output under `loelm/experimental_runs/`, tags best and optional final checkpoints experimental-only, and can be used to research-fine-tune a correctly isolated experimental base. The inference service's `reject_experimental_checkpoint` check was not weakened or removed.
- No wrapper was invoked for a full run. BPE artifact and generated datasets/results are local ignored research artifacts, not additions to production checkpoints or frozen evaluation files.

## Sanity tests and results

- Added grouped-boundary parsing, source QA/provenance, stratified split, explicit role formatting, BPE role-ID/round-trip, EOS target, answer truncation rejection, experimental output-path/metadata, and inference-guard tests.
- A tiny, synthetic, **in-memory** two-pair SFT overfit test trained 280 updates only on `A? → x` and `B? → y`. It reproduced `x` and `y` for their respective prompts and stopped at EOS for both; loss fell below 10% of its initial value. No checkpoint was saved. This validates learning mechanics only; it is not a quality or generalization result.
- The full selected regression set passed: **53 tests**. Some existing trainer unit tests each execute one-step toy runs in temporary directories and remove their artifacts; none touch a protected checkpoint.
- Exact generated-data/report hashes and detailed tokenizer/context measurements are in the ignored local directory `loelm/data/pipeline_redesign_v1/` and `loelm/experimental_runs/pipeline-redesign-v1/`. Reproduce with:

```sh
PYTHONPATH=loelm .venv/bin/python -m loelm.build_assistant_dataset \
  --output-dir loelm/data/pipeline_redesign_v1 --validation-fraction 0.1
.venv/bin/python loelm/train_tokenizer.py \
  --data loelm/data/candidate_training.txt \
  --output loelm/experimental_runs/pipeline-redesign-v1/tokenizer-2048.json \
  --vocab-size 2048 --min-frequency 2
.venv/bin/python loelm/compare_redesign.py \
  --bpe loelm/experimental_runs/pipeline-redesign-v1/tokenizer-2048.json \
  --train-text loelm/data/candidate_training.txt \
  --heldout-text loelm/data/candidate_test.txt \
  --sft-train loelm/data/pipeline_redesign_v1/train.jsonl \
  --sft-validation loelm/data/pipeline_redesign_v1/validation.jsonl
OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 .venv/bin/python loelm/benchmark_context.py \
  --vocab-size 2048 --lengths 128 256 512 576 --batch-size 4
PYTHONPATH=loelm .venv/bin/python -m unittest \
  loelm.test_build_assistant_dataset loelm.test_conversation_format \
  loelm.test_finetune loelm.test_bpe_tokenizer loelm.test_pipeline_sanity \
  loelm.test_redesigned_experimental loelm.test_checkpoint_guard \
  loelm.test_model loelm.test_tokenizer loelm.test_train \
  loelm.test_evaluate_prompts
```

## Not yet evaluated / go-forward decision

There is **no redesigned model checkpoint yet**, so there are no honest new-model generations, repetition/coherence/relevance/stopping metrics, or generation-level comparison against v2. The prior v2 failure evidence remains applicable, but this implementation alone does not prove the redesign cures it. After an explicitly authorized isolated run, compare against v2 using the separate 40-prompt `candidate-evaluation-v1/prompts.jsonl`; add blinded human ratings for relevance, coherence, correctness and stop behavior. Do not train on that reviewer set. The 155-row source-derived split is development-only and has pretraining-source overlap.

**Readiness decision updated after the source-row audit: no-go for pilot at this time.** The generator, tokenizer, masks and output guards pass mechanical checks, but 89 rows (only 8 conversation training turns), the narrow FAQ focus, Taskmaster pretraining contamination, and pretraining-overlapping SFT development split do not support a credible quality pilot. Before reconsidering: (1) curate substantially more approved, human-reviewed general conversations/explanations and knowledge QAs; (2) either exclude the Taskmaster document from the redesigned pretraining corpus or review/transform it with explicit tool-use context; (3) create a document-level held-out validation source excluded from both tokenizer/pretraining fit and SFT training; (4) retain the independent 40-prompt test set and add blinded quality ratings. No checkpoint training, generation evaluation or promotion was performed.

## Checkpoint integrity

Hashes are unchanged:
- v2: `ea85e22d33b581da2f4098c8e29a0066b5b3816d2fafe0bce180f8f6b9197b2d`
- Experimental candidate: `e9bad4846b8de6be3c62271faa835766a2405e742bbd2ec923ed3aa977ba5066`
