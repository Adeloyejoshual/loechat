# LoeLM Independent Knowledge, Retrieval, Updating and Continuous Training System — V1

## Status and safety boundary

This V1 adds a server-side knowledge-store schema and retrieval path intended for the repository's PostgreSQL-compatible database. Provider-level migration compatibility and live database behavior have not been verified (no database connection configuration is available in this workspace). It does not use an AI API: only the configured LoeLM inference service generates chat answers. Tavily remains optional and opt-in, and is retrieval-only. Untrusted content is never treated as an instruction and is not automatically copied into approved records or training data. This branch is not deployed; production checkpoint and existing experimental runs are unchanged.

## Existing infrastructure

The application uses `backend/config/database.js` for the existing TLS-validated PostgreSQL-compatible pool. `backend/database/schema.sql` defines users, bearer sessions, conversations, messages and per-user memories. `backend/middleware/authMiddleware.js` authenticates sessions; `backend/middleware/rateLimit.js` provides a process-local fixed-window limiter. `backend/controllers/aiController.js` calls LoeLM and optional `backend/services/webSearchService.js`; `backend/services/promptBuilder.js` protects the verified 127-byte model-input limit. No embeddings/vector database were present, so V1 uses normalized term overlap and freshness-aware ranking.

## Schema / migration

Apply `backend/database/migrations/001_knowledge_memory.sql` to the configured database using the provider's SQL console or an authorized migration runner. It is additive and does not alter user memories. It creates:

- `knowledge_source_policies`: reviewed hostname policy with explicit storage/training permissions and evidence.
- `knowledge_records`, `knowledge_versions`: immutable version content/hash/provenance, verification, freshness, review states and reversible parent-version linkage.
- `knowledge_record_terms`: indexed lexical retrieval terms.
- `knowledge_update_queue`: untrusted candidates, evidence, conflict metadata and review state.
- `knowledge_audit_events`: actor/action/version references and privacy-minimal detail.
- `knowledge_admins` is reserved for future managed delegation; current API authorization is an explicit deployment environment allowlist, not self-granting.

The source policy table intentionally has no seed data. A hostname becomes eligible only after an authorized operator records and independently verifies its licence/permission evidence and sets `verification_status='verified'`, `storage_allowed=true`; training additionally requires `training_allowed=true`. Do not infer rights from public availability. SQL now uses standard PostgreSQL `VARCHAR`/`TEXT`/`BOOLEAN` types, but provider/version compatibility still must be verified against the actual PostgreSQL server before production use.

## Implementation files and API

- `backend/services/knowledgeService.js`: term extraction, internal retrieval, URL validation, candidate submission, transactional version approval.
- `backend/controllers/knowledgeController.js`, `backend/routes/knowledge.js`: authenticated API and admin gate.
- `server.js`: mounts `/api/knowledge`.
- `backend/controllers/aiController.js`: performs internal retrieval before optional web retrieval, feeds compact evidence to LoeLM, returns source metadata.
- `backend/services/knowledgeService.test.js`: pure behavior tests.

All API endpoints require bearer authentication and share a per-user 60-request/minute process-local limit. `GET /api/knowledge/search?q=...`, `GET /records/:id`, and `GET /records/:id/history` are available to signed-in users. `POST /candidates` accepts a candidate with title/topic/category/content/summary/source URL and optional licence details/evidence; it queues only, never trusts user claims. HTTPS is required; credentials in URLs, localhost, `.local`, and literal IPv4 URLs are rejected. `GET /review-queue`, `POST /candidates/:id/approve`, `POST /records/:id/verify`, and `POST /records/:id/outdated` require the user id to be explicitly listed in server-only `LOECHAT_KNOWLEDGE_ADMIN_IDS` (comma-separated UUIDs). Never expose this variable to browser configuration. Do not configure arbitrary account IDs as administrators without an independently controlled operator process.

Approval is transactional, checks verified hostname policy/storage rights, rejects exact duplicate hashes, assigns sequential version numbers and links the prior version, refreshes lexical terms, sets a review date and writes an audit event. Unverified, retrieval-only, unknown-rights and conflicting candidates remain pending and cannot become active knowledge. Approval is a human-controlled operation; there is no background autonomous approval. Marking a record outdated excludes it from approved retrieval until it is reviewed. Verification renews the active version's timestamp and review date.

## Retrieval and Tavily

Chat queries first search approved records whose active version is `verified` or `corroborated`; ranking is term overlap multiplied by a freshness factor, with recent verification as a tie-breaker. Up to three compact summaries and source URLs are passed as evidence. The original current user turn retains prompt-builder priority; the total input remains capped at 127 UTF-8 bytes, and the existing 127-byte web-context safeguard still applies (combined evidence can be truncated). LoeLM remains the sole final-response generator except for existing explicitly labelled built-in responses.

Tavily remains retrieval-only and is never persisted by chat or automatically enters the training corpus. Explicit user-requested search remains supported. Additionally, setting server-only `LOECHAT_AUTO_KNOWLEDGE_SEARCH=true` enables best-effort search for a narrow factual-query heuristic only when no approved internal match exists; greetings and non-factual turns do not trigger it. Automatic search failures fall back to LoeLM. The result must not be represented as verified internal knowledge. This fallback was code-tested as part of the suite but not exercised against Tavily because credentials are not configured.

## Training-data pipeline and deployment gate

This V1 does **not** implement continuous dataset construction, training, held-out evaluation, or checkpoint promotion. The repository's English source manifest/rights validator remains a separate declaration validator; it is not legal review. Existing experimental Taskmaster SFT candidate remains isolated and must not be reused or promoted. Do not auto-ingest approved knowledge either: future training export must select only `training_eligible=true` versions with a verified policy allowing training, English content, documented provenance, content hash, sensitive-data screening, quality review, deduplication and held-out exclusion. Produce immutable versioned dataset manifests and hashes. Candidate evaluation must cover coherence, factuality, retrieval, multi-turn consistency, repetition/diversity, EOS, prompt preservation, hallucination rate and held-out performance. Keep production checkpoint unchanged unless an explicit, separately authorized deployment gate is implemented and passes. No evaluation metrics are claimed by this report.

## Validation, limits and operations

Run `npm test`, `npm run build`, `npm run check`, `node --test backend/services/knowledgeService.test.js`, and `git diff --check`. Existing Python/model tests should also be run in the repository's configured environment. Validate migration on a disposable database first. Back up the database, then apply migration. Configure admin UUIDs only in server environment after the corresponding user identities are verified. Seed a source policy only after documented rights review. Verify API authorization, TLS, backup/restore, audit retention and provider-specific SQL compatibility before rollout.

Known V1 limitations: lexical rather than semantic retrieval; no source-policy management UI/API; no automatic Tavily fallback or refresh/research retries; no automated conflict adjudication; no distributed rate limiter; no admin audit-log listing endpoint; candidate provenance evidence is operator-provided and requires review; no training/export pipeline; and no production deployment. Content version history is append-only by API but database owners can modify rows. URL checks reject obvious local targets but are not a fetch proxy/SSRF control (V1 does not fetch candidate URLs). Review policies and security controls before production.
