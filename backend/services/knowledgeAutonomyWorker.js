import { getDatabasePool } from "../config/database.js";
import { searchWeb } from "./webSearchService.js";
import { processResearchResults } from "./autonomousKnowledgePipeline.js";

let timer=null, running=false;
const INTERVAL_MS=15*60*1000, BATCH=5;
export async function runKnowledgeAutonomyCycle(){
 if(running)return {skipped:"cycle_in_progress"};running=true;const db=getDatabasePool();let processed=0;
 try{
  const due=await db.query(`UPDATE loechat.knowledge_records SET record_status='stale',updated_at=now() WHERE record_status='approved' AND next_review_at<=now() RETURNING id,topic`);
  for(const record of due.rows)await db.query(`INSERT INTO loechat.knowledge_research_jobs(query_text,record_id,job_status,next_attempt_at) VALUES($1,$2,'queued',now())`,[record.topic,record.id]);
  for(let i=0;i<BATCH;i++){
   const claim=await db.query(`UPDATE loechat.knowledge_research_jobs SET job_status='running',attempts=attempts+1,updated_at=now() WHERE id=(SELECT id FROM loechat.knowledge_research_jobs WHERE job_status IN ('queued','retry') AND next_attempt_at<=now() AND attempts<max_attempts ORDER BY next_attempt_at,created_at LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING id,query_text,record_id,attempts,max_attempts`);
   const job=claim.rows[0];if(!job)break;
   try{
    const web=await searchWeb(job.query_text);const decisions=await processResearchResults(job.query_text,web.results);
    const approved=decisions.some(d=>d.status==="approved");const disputed=decisions.some(d=>d.status==="disputed");
    const status=approved?"resolved":job.attempts>=job.max_attempts?(disputed?"disputed":"exhausted"):"retry";
    const delay=Math.min(30,2**Math.min(job.attempts,5));
    await db.query(`UPDATE loechat.knowledge_research_jobs SET job_status=$1,last_result_count=$2,last_error_code=NULL,next_attempt_at=now()+($3::INT*INTERVAL '1 day'),updated_at=now() WHERE id=$4`,[status,web.results.length,delay,job.id]);processed++;
   }catch(error){const status=job.attempts>=job.max_attempts?"exhausted":"retry";const delay=Math.min(30,2**Math.min(job.attempts,5));await db.query(`UPDATE loechat.knowledge_research_jobs SET job_status=$1,last_error_code=$2,next_attempt_at=now()+($3::INT*INTERVAL '1 day'),updated_at=now() WHERE id=$4`,[status,String(error.code||"research_error").slice(0,80),delay,job.id]);processed++;}
  }
  return {processed,staleQueued:due.rows.length};
 }finally{running=false;}
}
export function startKnowledgeAutonomyWorker(){
 if(timer||process.env.LOECHAT_AUTONOMY_ENABLED!=="true")return false;
 timer=setInterval(()=>runKnowledgeAutonomyCycle().catch(error=>console.error(`[knowledge-autonomy] cycle failed: ${error.code||"database_or_provider_error"}`)),INTERVAL_MS);
 timer.unref?.();
 runKnowledgeAutonomyCycle().catch(error=>console.error(`[knowledge-autonomy] initial cycle failed: ${error.code||"database_or_provider_error"}`));
 return true;
}
export function stopKnowledgeAutonomyWorker(){if(timer){clearInterval(timer);timer=null;}}
