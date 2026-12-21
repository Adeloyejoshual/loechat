import { createHash } from "node:crypto";
import { getDatabasePool } from "../config/database.js";

let knowledgeSchemaUnavailable = false;
export const isMissingKnowledgeSchema = error => ["42P01", "3F000"].includes(error?.code);
const STOP = new Set(["about", "after", "again", "also", "been", "being", "could", "does", "from", "have", "into", "just", "more", "most", "other", "some", "than", "that", "them", "there", "these", "they", "this", "those", "what", "when", "where", "which", "with", "would", "your"]);
export function knowledgeTerms(text) {
  return [...new Set((String(text).toLowerCase().match(/[a-z0-9]{3,}/g) || []).filter(term => !STOP.has(term)))].slice(0, 32);
}

export async function retrieveKnowledge(query, limit = 3) {
  if (knowledgeSchemaUnavailable) return [];
  const terms = knowledgeTerms(query);
  if (!terms.length) return [];
  try {
    const result = await getDatabasePool().query(
      `SELECT r.id, r.title, r.topic, r.category, r.active_version, r.next_review_at,
              v.concise_summary, v.source_url, v.source_title, v.verification_status,
              v.last_verified_at, v.usage_permission,
              count(t.term)::INT AS overlap,
              CASE WHEN r.next_review_at < now() THEN 0.5 ELSE 1 END AS freshness
       FROM loechat.knowledge_record_terms t
       JOIN loechat.knowledge_records r ON r.id=t.record_id
       JOIN loechat.knowledge_versions v ON v.record_id=r.id AND v.version_number=r.active_version
       WHERE t.term = ANY($1::TEXT[]) AND r.record_status='approved'
         AND v.verification_status IN ('verified','corroborated')
       GROUP BY r.id, v.id
       ORDER BY (count(t.term) * CASE WHEN r.next_review_at < now() THEN 0.5 ELSE 1 END) DESC,
                v.last_verified_at DESC NULLS LAST
       LIMIT $2`, [terms, Math.min(5, Math.max(1, limit))]);
    return result.rows;
  } catch (error) {
    // Knowledge is an optional augmentation: pre-migration databases must keep
    // ordinary chat available while returning no internal records.
    if (isMissingKnowledgeSchema(error)) {
      knowledgeSchemaUnavailable = true;
      console.warn("[knowledge] schema is not installed; internal retrieval disabled until service restart after migration.");
      return [];
    }
    throw error;
  }
}

export function formatKnowledgeContext(records) {
  return records.map((r, i) => `[${i + 1}] ${r.title}: ${r.concise_summary} (source: ${r.source_url})`).join("\n");
}

export function isKnowledgeAdmin(userId) {
  const allowed = new Set((process.env.LOECHAT_KNOWLEDGE_ADMIN_IDS || "").split(",").map(x => x.trim()).filter(Boolean));
  return allowed.has(userId);
}

function safeUrl(value) {
  try {
    const url = new URL(value);
    if (url.protocol !== "https:" || url.username || url.password || url.hostname === "localhost" || url.hostname.endsWith(".local") || /^\d+(\.\d+){3}$/.test(url.hostname)) return null;
    return { url: url.href.slice(0, 2048), domain: url.hostname.toLowerCase() };
  } catch { return null; }
}

export async function enqueueKnowledgeCandidate({ actorId, title, topic, category, content, summary, sourceUrl, sourceTitle, license, licenseEvidenceUrl, permission = "unknown", evidence = [] }) {
  if (![title, topic, category, content, summary, sourceUrl, sourceTitle].every(x => typeof x === "string") || title.length > 300 || topic.length > 300 || category.length > 64 || content.length < 20 || content.length > 30000 || summary.length > 4000 || sourceTitle.length > 500 || !Array.isArray(evidence) || evidence.length > 10) throw Object.assign(new Error("Invalid knowledge candidate fields."), { status: 400 });
  const sensitivePattern = /(?:[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}|\b(?:\+?\d[\d .()-]{7,}\d)\b|\b(?:password|api[_ -]?key|secret)\s*[:=])/i;
  if ([title, topic, content, summary, sourceTitle].some(value => sensitivePattern.test(value))) throw Object.assign(new Error("Candidate appears to contain contact or secret data and was rejected."), { status: 400 });
  const parsed = safeUrl(sourceUrl);
  const licenseEvidence = safeUrl(licenseEvidenceUrl);
  if (!parsed || (licenseEvidenceUrl && !licenseEvidence)) throw Object.assign(new Error("Source and licence evidence must be safe HTTPS URLs."), { status: 400 });
  const hash = createHash("sha256").update(content.trim()).digest("hex");
  const db = getDatabasePool();
  const policy = await db.query("SELECT * FROM loechat.knowledge_source_policies WHERE hostname=$1 AND verification_status='verified'", [parsed.domain]);
  const sourcePolicy = policy.rows[0];
  const trusted = sourcePolicy?.storage_allowed === true && sourcePolicy?.verification_status === "verified";
  // Never accept a submitter's permission claim as the source of truth.
  const effectivePermission = trusted
    ? (sourcePolicy.training_allowed === true && permission === "training_allowed" ? "training_allowed" : "storage_allowed")
    : "unknown";
  const status = trusted ? "corroboration_pending" : "license_pending";
  const queued = await db.query(`INSERT INTO loechat.knowledge_update_queue
    (candidate_title,topic,category,candidate_content,concise_summary,content_hash,source_url,source_title,source_domain,source_policy_id,source_license,license_evidence_url,attribution,usage_permission,candidate_status,evidence,created_by)
    VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16::JSONB,$17) RETURNING id,candidate_status,created_at`,
  [title.trim(), topic.trim(), category.trim(), content.trim(), summary.trim(), hash, parsed.url, sourceTitle.trim(), parsed.domain, sourcePolicy?.id || null, license || sourcePolicy?.source_license || null, licenseEvidence?.url || sourcePolicy?.license_evidence_url || null, sourcePolicy?.attribution || null, effectivePermission, status, JSON.stringify(evidence), actorId]);
  await db.query(`INSERT INTO loechat.knowledge_audit_events(actor_user_id,action,update_id,detail) VALUES($1,'candidate_submitted',$2,$3::JSONB)`, [actorId, queued.rows[0].id, JSON.stringify({ domain: parsed.domain, contentHash: hash, status })]);
  return queued.rows[0];
}

export async function approveCandidate(actorId, candidateId, note = "") {
  const db = getDatabasePool(); const client = await db.connect();
  try {
    await client.query("BEGIN");
    const found = await client.query(`SELECT q.*,p.storage_allowed,p.training_allowed,p.verification_status AS policy_status,p.default_review_interval_days
      FROM loechat.knowledge_update_queue q LEFT JOIN loechat.knowledge_source_policies p ON p.id=q.source_policy_id
      WHERE q.id=$1 FOR UPDATE`, [candidateId]);
    const q = found.rows[0];
    if (!q || q.candidate_status !== "corroboration_pending" || q.policy_status !== "verified" || q.storage_allowed !== true || !["storage_allowed", "training_allowed"].includes(q.usage_permission)) throw Object.assign(new Error("Candidate is not eligible for approval; verified storage permission is required."), { status: 409 });
    const key = createHash("sha256").update(`${q.category.toLowerCase()}|${q.topic.toLowerCase()}`).digest("hex");
    let record = (await client.query("SELECT * FROM loechat.knowledge_records WHERE canonical_key=$1 FOR UPDATE", [key])).rows[0];
    if (!record) record = (await client.query(`INSERT INTO loechat.knowledge_records(canonical_key,title,topic,category,record_status,review_interval_days,created_by)
      VALUES($1,$2,$3,$4,'pending',$5,$6) RETURNING *`, [key,q.candidate_title,q.topic,q.category,q.default_review_interval_days || 90,actorId])).rows[0];
    const previous = record.active_version ? (await client.query("SELECT id FROM loechat.knowledge_versions WHERE record_id=$1 AND version_number=$2", [record.id,record.active_version])).rows[0]?.id : null;
    const duplicate = await client.query("SELECT id FROM loechat.knowledge_versions WHERE record_id=$1 AND content_hash=$2", [record.id,q.content_hash]);
    if (duplicate.rows[0]) throw Object.assign(new Error("This exact knowledge version already exists."), { status: 409 });
    const versionNumber = (record.active_version || 0) + 1;
    const version = (await client.query(`INSERT INTO loechat.knowledge_versions
      (record_id,version_number,original_question,retrieved_content,concise_summary,content_hash,source_url,source_title,source_domain,retrieved_at,last_verified_at,source_license,license_evidence_url,attribution,usage_permission,verification_status,training_eligible,evidence,previous_version_id,change_reason,created_by)
      VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,now(),now(),$10,$11,$12,$13,'verified',$14,$15::JSONB,$16,$17,$18) RETURNING id`,
      [record.id,versionNumber,q.topic,q.candidate_content,q.concise_summary,q.content_hash,q.source_url,q.source_title,q.source_domain,q.source_license,q.license_evidence_url,q.attribution,q.usage_permission,q.usage_permission==='training_allowed' && q.training_allowed===true,JSON.stringify(q.evidence),previous,note.slice(0,2000),actorId])).rows[0];
    await client.query(`UPDATE loechat.knowledge_records SET record_status='approved',active_version=$1,approved_by=$2,updated_at=now(),next_review_at=now()+($3::INT * INTERVAL '1 day') WHERE id=$4`, [versionNumber,actorId,q.default_review_interval_days || 90,record.id]);
    await client.query("DELETE FROM loechat.knowledge_record_terms WHERE record_id=$1", [record.id]);
    const terms = knowledgeTerms(`${q.candidate_title} ${q.topic} ${q.category} ${q.concise_summary}`);
    for (const term of terms) await client.query("INSERT INTO loechat.knowledge_record_terms(record_id,term) VALUES($1,$2) ON CONFLICT DO NOTHING", [record.id,term]);
    await client.query("UPDATE loechat.knowledge_update_queue SET candidate_status='approved',record_id=$1,reviewed_by=$2,reviewed_at=now(),review_note=$3,updated_at=now() WHERE id=$4", [record.id,actorId,note.slice(0,2000),candidateId]);
    await client.query(`INSERT INTO loechat.knowledge_audit_events(actor_user_id,action,record_id,version_id,update_id,detail) VALUES($1,'candidate_approved',$2,$3,$4,$5::JSONB)`, [actorId,record.id,version.id,candidateId,JSON.stringify({versionNumber,contentHash:q.content_hash})]);
    await client.query("COMMIT"); return { recordId:record.id,versionId:version.id,versionNumber };
  } catch(e) { await client.query("ROLLBACK").catch(()=>{}); throw e; } finally { client.release(); }
}
