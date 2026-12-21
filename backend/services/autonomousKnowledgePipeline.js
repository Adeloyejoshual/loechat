import { getDatabasePool } from "../config/database.js";
import { approveCandidate, enqueueKnowledgeCandidate } from "./knowledgeService.js";
import { similarity, validateEvidenceCandidate } from "./autonomousKnowledge.js";

const MIN_SIMILARITY=0.28;
export async function autonomouslyReviewCandidate(candidateId){
 const db=getDatabasePool();
 const found=await db.query(`SELECT q.*,p.storage_allowed,p.training_allowed,p.verification_status AS policy_status
 FROM loechat.knowledge_update_queue q LEFT JOIN loechat.knowledge_source_policies p ON p.id=q.source_policy_id WHERE q.id=$1`,[candidateId]);
 const q=found.rows[0];if(!q)return {status:"missing"};
 const ev=Array.isArray(q.evidence)?q.evidence:JSON.parse(q.evidence||"[]");
 const domains=[...new Set(ev.map(item=>{try{const u=new URL(item.url);return u.protocol==="https:"?u.hostname.toLowerCase():""}catch{return ""}}).filter(Boolean))];
 const policies=await db.query(`SELECT hostname,storage_allowed,training_allowed,verification_status FROM loechat.knowledge_source_policies WHERE hostname=ANY($1::TEXT[])`,[domains]);
 const allowed=new Set(policies.rows.filter(p=>p.storage_allowed&&p.verification_status==="verified").map(p=>p.hostname));
 const verifiedEvidence=ev.filter(item=>{try{return allowed.has(new URL(item.url).hostname.toLowerCase())}catch{return false}}).map(item=>({...item,domain:new URL(item.url).hostname.toLowerCase()}));
 const verdict=validateEvidenceCandidate({title:q.candidate_title,content:q.candidate_content,summary:q.concise_summary,evidence:verifiedEvidence});
 if(q.policy_status!=="verified"||q.storage_allowed!==true||!verdict.eligible){
  const status=q.policy_status!=="verified"||q.storage_allowed!==true?"license_pending":"conflict";
  await db.query("UPDATE loechat.knowledge_update_queue SET candidate_status=$1,conflict_details=$2::JSONB,updated_at=now() WHERE id=$3",[status,JSON.stringify(verdict.reasons),candidateId]);
  await db.query(`INSERT INTO loechat.knowledge_research_jobs(query_text,job_status,next_attempt_at) SELECT $1,'retry',now()+INTERVAL '6 hours' WHERE NOT EXISTS(SELECT 1 FROM loechat.knowledge_research_jobs WHERE lower(query_text)=lower($1) AND job_status IN ('queued','retry','running') AND created_at>now()-INTERVAL '1 day')`,[q.topic||q.candidate_title]);
  return {status:"quarantined",reasons:verdict.reasons};
 }
 const approved=await approveCandidate(null,candidateId,"Autonomous validation passed: verified storage policy, independent evidence, content safety and quality gates.");
 return {status:"approved",...approved};
}
export async function processResearchResults(query,results) {
 const db=getDatabasePool();
 const valid=(Array.isArray(results)?results:[]).filter(r=>typeof r?.url==="string"&&typeof r?.description==="string"&&r.description.trim().length>=40);
 const domains=[...new Set(valid.map(r=>{try{return new URL(r.url).hostname.toLowerCase()}catch{return ""}}).filter(Boolean))];
 const policies=await db.query(`SELECT * FROM loechat.knowledge_source_policies WHERE hostname=ANY($1::TEXT[]) AND verification_status='verified' AND storage_allowed=true`,[domains]);
 const policyByHost=new Map(policies.rows.map(p=>[p.hostname,p]));
 const outputs=[];
 for(const result of valid){
  let host;try{const u=new URL(result.url);if(u.protocol!=="https:"||u.username||u.password)continue;host=u.hostname.toLowerCase();}catch{continue;}
  const policy=policyByHost.get(host);if(!policy)continue;
  const concordant=valid.filter(other=>{try{return new URL(other.url).hostname.toLowerCase()!==host&&similarity(result.description,other.description)>=MIN_SIMILARITY&&policyByHost.has(new URL(other.url).hostname.toLowerCase())}catch{return false}});
  const evidence=[result,...concordant].slice(0,5).map(item=>({url:item.url,title:item.title||"",domain:new URL(item.url).hostname.toLowerCase(),content:item.description}));
  const summary=result.description.trim().slice(0,4000);
  const decision=validateEvidenceCandidate({title:String(result.title||query).slice(0,300),content:summary,summary,evidence});
  if(!decision.eligible){
   // Uncertain research is persisted only as a metadata/hash queue entry when source policy
   // proves storage permission. It is explicitly a conflict, not active factual knowledge.
   if(evidence.length>=2){
    const candidate=await enqueueKnowledgeCandidate({actorId:null,title:String(result.title||query).slice(0,300),topic:query.slice(0,300),category:"web-research",content:summary,summary,sourceUrl:result.url,sourceTitle:String(result.title||host).slice(0,500),permission:policy.training_allowed?"training_allowed":"storage_allowed",evidence});
    if(candidate?.id){await db.query("UPDATE loechat.knowledge_update_queue SET candidate_status='conflict',conflict_details=$1::JSONB WHERE id=$2",[JSON.stringify(decision.reasons),candidate.id]);outputs.push({status:"disputed",candidateId:candidate.id,reasons:decision.reasons});}
   }
   continue;
  }
  // Compare against an existing active claim. Similarity alone cannot resolve a contradiction.
  const canonicalQuery=query.trim().toLowerCase();
  const existing=await db.query(`SELECT r.id,r.active_version,v.concise_summary FROM loechat.knowledge_records r JOIN loechat.knowledge_versions v ON v.record_id=r.id AND v.version_number=r.active_version WHERE lower(r.topic)=lower($1) AND r.record_status='approved' LIMIT 1`,[canonicalQuery]);
  if(existing.rows[0]&&similarity(summary,existing.rows[0].concise_summary)<MIN_SIMILARITY){
   await db.query("UPDATE loechat.knowledge_records SET record_status='disputed',updated_at=now() WHERE id=$1",[existing.rows[0].id]);
   const queued=await enqueueKnowledgeCandidate({actorId:null,title:String(result.title||query).slice(0,300),topic:query.slice(0,300),category:"web-research",content:summary,summary,sourceUrl:result.url,sourceTitle:String(result.title||host).slice(0,500),permission:policy.training_allowed?"training_allowed":"storage_allowed",evidence});
   await db.query("UPDATE loechat.knowledge_update_queue SET candidate_status='conflict',record_id=$1,conflict_details=$2::JSONB WHERE id=$3",[existing.rows[0].id,JSON.stringify([{activeSummary:existing.rows[0].concise_summary,candidateSummary:summary,evidence}]),queued.id]);
   await db.query(`INSERT INTO loechat.knowledge_research_jobs(query_text,record_id,job_status,next_attempt_at) VALUES($1,$2,'retry',now()+INTERVAL '6 hours')`,[query,existing.rows[0].id]);
   outputs.push({status:"disputed",recordId:existing.rows[0].id,candidateId:queued.id});continue;
  }
  const candidate=await enqueueKnowledgeCandidate({actorId:null,title:String(result.title||query).slice(0,300),topic:query.slice(0,300),category:"web-research",content:summary,summary,sourceUrl:result.url,sourceTitle:String(result.title||host).slice(0,500),permission:policy.training_allowed?"training_allowed":"storage_allowed",evidence});
  try{const approved=await approveCandidate(null,candidate.id,"Autonomous approval: verified storage-policy source, sensitive-data checks, and independent corroboration passed.");outputs.push({status:"approved",...approved});}
  catch(error){outputs.push({status:"quarantined",candidateId:candidate.id,reason:error.code||"approval_guard_failed"});}
 }
 if(!outputs.some(item=>item.status==="approved")) {
  await db.query(`INSERT INTO loechat.knowledge_research_jobs(query_text,job_status,next_attempt_at)
    SELECT $1,'retry',now()+INTERVAL '6 hours'
    WHERE NOT EXISTS (SELECT 1 FROM loechat.knowledge_research_jobs WHERE lower(query_text)=lower($1) AND job_status IN ('queued','retry','running') AND created_at>now()-INTERVAL '1 day')`,[query.slice(0,2000)]);
 }
 return outputs;
}
