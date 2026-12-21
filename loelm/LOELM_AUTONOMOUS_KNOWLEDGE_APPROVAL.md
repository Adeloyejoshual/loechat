# LoeLM Fully Automatic Knowledge Approval — Implementation and Test Report

Owner: Adeloye Joshua Damilare (as identified by project owner). This is a project-owner attribution only; third-party rights remain separate. No software licence has been selected or changed.

## Accurate status

This change implements an **automated decision path** for candidates and corroborated Tavily snippets, with fail-closed licensing and evidence checks, chunking utilities, durable research retries, and a rights-gated dataset exporter. It does **not** meet the user's end-to-end completion criterion yet: the database and Tavily credentials are unavailable in this environment, no real records could be ingested/approved/versioned, no real dataset could be exported, and no independent training/evaluation was run. Tests of pure functions do not demonstrate end-to-end database acceptance. Do not represent this as operationally validated autonomy.

## Automated approval behavior

- `backend/services/autonomousKnowledge.js` implements deterministic text chunking, a basic lexical overlap score, and candidate screening for field lengths, contact/secret-like content, at least two distinct evidence domains, and a minimal overlap gate.
- `backend/services/autonomousKnowledgePipeline.js` checks each evidence hostname against the verified `knowledge_source_policies` table. All evidence used for auto-approval must come from distinct verified domains with storage permission. A candidate passes the deterministic quality/security/evidence gate, then calls the existing transactional `approveCandidate` path without an admin actor. Existing version hashes/history, term indexing and audit event creation are reused.
- `backend/controllers/knowledgeController.js` now runs eligible authenticated submissions through automatic review rather than leaving eligible ordinary candidates for an administrator. Invalid/uncertain candidates are marked `license_pending` or `conflict`, not activated as facts. The legacy review endpoints remain for compatibility but are not needed for an eligible candidate.
- Automatic chat research can submit results to this pipeline only when the server enables both relevant behavior and has Tavily configured. Tavily descriptions are not directly trusted; eligibility requires verified source policies and independent corroboration. Search results are not themselves final answers: LoeLM remains the response generator.
- An unresolved collision with an active record marks that record `disputed`, stores the competing candidate/evidence, and creates a durable retry job. Prior approved versions are retained.

## Documents/chunks and retries

`chunkDocument()` splits large UTF-8 text by paragraph/sentence preference with bounded chunks and overlap. It is a tested utility, not a full crawler/document-ingestion endpoint: there is currently no document fetcher or automatic parser wired to this utility. `002_autonomous_knowledge.sql` adds `knowledge_research_jobs` and due indexes. `knowledgeAutonomyWorker.js` schedules stale records and bounded Tavily retries with exponential day delays and capped attempts. It runs only when `LOECHAT_AUTONOMY_ENABLED=true`. Automatic factual chat retrieval/ingestion is gated separately by `LOECHAT_AUTO_KNOWLEDGE_SEARCH=true` and the existing server-side Tavily key. Both are opt-in; no owner action is needed for each candidate once required source policy is present.

## Rights and uncertainty boundaries

No automated system can infer legal rights just because content is public or search returned it. Records are auto-approved only for hostnames whose policy is explicitly verified and allows storage; training uses only versions marked eligible with `training_allowed` backed by the verified policy. Unknown/unverified policy blocks approval and training. This policy registry requires a legitimate initial rights/evidence setup; that is source governance, not per-page review. The rule-based corroboration threshold is only a baseline and can make mistakes; adversarial prompt injection is never executed, but dedicated semantic quality/security evaluation remains necessary. Do not use the current rule set for unrestricted web ingestion without adversarial testing.

## Training preparation

`backend/services/knowledgeDataset.js` builds JSONL prompt/completion examples only from active, verified versions whose version and source policy both explicitly allow training. It deduplicates normalized summaries, records source/version provenance and SHA-256 hashes, and writes immutable artifacts only under `loelm/experimental_runs/knowledge-datasets/`. `npm run knowledge:dataset:export` runs this exporter. It is not automatically scheduled and does not start training. Existing experimental training authorization and isolated trainer safeguards remain; this change does not manufacture authorization, bypass rights checks, run a trainer, promote a checkpoint, or alter the production checkpoint.

## Migration and activation

- V1 schema: `backend/database/migrations/001_knowledge_memory.sql`.
- V2 additions: `backend/database/migrations/002_autonomous_knowledge.sql`.
- Test-only migration runner/rollback: `backend/database/migrate-knowledge.js` and `backend/database/rollback-knowledge-test.js`; both require `DATABASE_URL` plus `KNOWLEDGE_TEST_DATABASE_URL`, enforce a separate database named exactly `loelm_test` on the same PostgreSQL host/port, compare actual server address/port, and use production only for read-only identity checks. DDL runs only through the test connection. They force TLS certificate verification and reuse `DATABASE_CA_CERT` for test if `KNOWLEDGE_TEST_DATABASE_CA` is blank. The runner stores migration SHA-256 checksums.
- `backend/database/knowledgeTestSafety.js` and its tests enforce these URL/TLS safeguards before database operations.
- `.env.knowledge-test.example` documents the test URL without inventing credentials or CA material.
- Integration check: `backend/database/knowledge.integration.test.js`.

No migration was applied in this environment. Missing values: `DATABASE_URL`, `DATABASE_CA_CERT`, `KNOWLEDGE_TEST_DATABASE_URL`, `KNOWLEDGE_TEST_DATABASE_CA`, and `TAVILY_API_KEY`. The deployed database provider/version is therefore unknown. The migration SQL dialect follows the repository's existing Cockroach-style `STRING` types, but provider compatibility has not been confirmed. Do not run migrations on production as part of this change.

## Tests and measured outcomes

Added pure tests in `backend/services/autonomousKnowledge.test.js` and `backend/services/knowledgeDataset.test.js`. They cover bounded chunking, independent-source acceptance/rejection, sensitive-data rejection, lexical similarity, training-rights filtering, deduplication, provenance and dataset hashing. They do not test database transaction behavior or full automated approval.

Run results in this workspace:

- `npm test`: passed, 24 tests.
- `node --test backend/services/autonomousKnowledge.test.js backend/services/knowledgeDataset.test.js backend/services/knowledgeService.test.js`: passed, 8 tests.
- `npm run test:knowledge:integration`: one test skipped because `KNOWLEDGE_TEST_DATABASE_URL` is unset; no real database pass.
- `npm run build`, `npm run check`, and `git diff --check`: passed.
- `.venv/bin/python -m unittest discover -s loelm -p 'test_*.py'`: passed, 150 tests; PyTorch warned NumPy is unavailable.
- Syntax checks for the autonomy pipeline, worker, dataset exporter, controllers and DB scripts: passed.

The tests exercise deterministic gates, not actual DB-backed approval. No live metrics for ingestion, auto-approval, dispute resolution, retries, dataset examples, training or model evaluation are available until the isolated DB and Tavily are configured.

## Still required before completion

1. Apply both migrations only on the provider-matched disposable database and test actual API auth, auto-approval, history, concurrency, all indexes/constraints, rollback/reapply and evidence conflicts.
2. Exercise Tavily using server-only credentials, rate-limit behavior and safe URL/policy enforcement.
3. Validate source-policy licensing evidence and legally acceptable storage/training scope. Ingest only policy-verified sources.
4. Run realistic false-positive/false-negative, prompt-injection, sensitive-data, source-independence and conflict benchmarks; tighten the gates before operational use.
5. Wire document parsing/chunk storage if full-document ingestion is intended; currently the chunker is a utility only.
6. Schedule rights-filtered dataset exports and verify train/held-out separation, then run an isolated experimental trainer with reproducible configuration and robust factual/conversational evaluations.
7. Implement a separately authorized, fail-closed promotion and rollback mechanism. Production deployment remains disabled.

## PostgreSQL test configuration and safe execution

Keep the existing production `DATABASE_URL` and `DATABASE_CA_CERT` in the normal server environment. In ignored `.env.knowledge-test`, set `KNOWLEDGE_TEST_DATABASE_URL` to the **same PostgreSQL hostname and port** with database path exactly `/loelm_test`, using an approved test role/credential. If both databases use the same private CA, leave `KNOWLEDGE_TEST_DATABASE_CA` blank to reuse `DATABASE_CA_CERT`; if the provider uses a publicly trusted certificate, leave both CA variables blank and Node TLS system trust remains enabled. Never set SSL verification off. `.env.knowledge-test.example` is a placeholder template, not a configured connection.

The migration and rollback tools refuse same-database targets, wrong test database names, different host/port, missing either URL, and disabled TLS. They perform production identity checks with read-only queries only. The integration test connects to both, prints database/version identity on success, then sends schema checks and rollback probes only to `loelm_test`. Currently the actual values are absent, so neither connection has been verified.

## Configuration (server-side only)

- `LOECHAT_AUTO_KNOWLEDGE_SEARCH=true`: opt-in factual-query Tavily retrieval and automatic candidate processing when there is no approved internal match.
- `LOECHAT_AUTONOMY_ENABLED=true`: start durable stale-record/retry worker; requires migrations and valid DB/Tavily settings.
- `TAVILY_API_KEY`: server secret only; never expose to frontend.
- Source policies must be seeded through the existing database only after rights review. No broad wildcard source policy is supported.
