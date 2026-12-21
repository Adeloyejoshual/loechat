-- Durable autonomous research retry queue. Apply only after migration 001.
CREATE TABLE IF NOT EXISTS loechat.knowledge_research_jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  query_text VARCHAR(2000) NOT NULL,
  record_id UUID REFERENCES loechat.knowledge_records(id) ON DELETE SET NULL,
  job_status VARCHAR(24) NOT NULL DEFAULT 'queued'
    CHECK (job_status IN ('queued','running','retry','resolved','disputed','exhausted','cancelled')),
  attempts INT NOT NULL DEFAULT 0 CHECK (attempts >= 0),
  max_attempts INT NOT NULL DEFAULT 8 CHECK (max_attempts BETWEEN 1 AND 20),
  next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_error_code VARCHAR(80),
  last_result_count INT NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS knowledge_research_due_idx
  ON loechat.knowledge_research_jobs(job_status,next_attempt_at);
CREATE INDEX IF NOT EXISTS knowledge_research_record_idx
  ON loechat.knowledge_research_jobs(record_id,created_at DESC);
