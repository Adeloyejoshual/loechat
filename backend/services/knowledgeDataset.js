import { createHash } from "node:crypto";
import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";
import { getDatabasePool } from "../config/database.js";

export function buildKnowledgeDataset(rows){
 const seen=new Set(), examples=[];
 for(const row of rows){
  const question=String(row.original_question||"").trim(),answer=String(row.concise_summary||"").trim();
  const normalized=answer.toLowerCase().replace(/\s+/g," ");
  if(!question||!answer||seen.has(normalized)||!row.training_eligible||row.usage_permission!=="training_allowed"||row.policy_training_allowed!==true)continue;
  seen.add(normalized);
  examples.push({prompt:question,completion:answer,provenance:{recordId:row.record_id,versionId:row.version_id,version:row.version_number,contentHash:row.content_hash,sourceUrl:row.source_url,sourceLicense:row.source_license}});
 }
 const jsonl=examples.map(x=>JSON.stringify(x)).join("\n")+(examples.length?"\n":"");
 return {examples,jsonl,sha256:createHash("sha256").update(jsonl).digest("hex"),count:examples.length};
}
export async function exportEligibleKnowledgeDataset({outputRoot=process.env.LOECHAT_KNOWLEDGE_DATASET_DIR||"loelm/experimental_runs/knowledge-datasets"}={}){
 const result=await getDatabasePool().query(`SELECT r.id AS record_id,v.id AS version_id,v.version_number,v.original_question,v.concise_summary,v.content_hash,v.source_url,v.source_license,v.usage_permission,v.training_eligible,p.training_allowed AS policy_training_allowed
 FROM loechat.knowledge_records r JOIN loechat.knowledge_versions v ON v.record_id=r.id AND v.version_number=r.active_version
 JOIN loechat.knowledge_source_policies p ON p.hostname=v.source_domain
 WHERE r.record_status='approved' AND v.verification_status='verified' AND v.training_eligible=true
   AND v.usage_permission='training_allowed' AND p.verification_status='verified' AND p.training_allowed=true
 ORDER BY r.id,v.version_number`);
 const dataset=buildKnowledgeDataset(result.rows);
 if(!dataset.count)throw new Error("No eligible rights-verified knowledge is available for dataset export.");
 const root=path.resolve(outputRoot), safeRoot=path.resolve("loelm/experimental_runs/knowledge-datasets");
 if(root!==safeRoot&&!root.startsWith(safeRoot+path.sep))throw new Error("Knowledge datasets may only be written under the isolated experimental dataset directory.");
 const id=`knowledge-${new Date().toISOString().replace(/[:.]/g,"-")}-${dataset.sha256.slice(0,12)}`;
 const dir=path.join(root,id);await mkdir(dir,{recursive:true});
 const manifest={datasetId:id,sha256:dataset.sha256,exampleCount:dataset.count,format:"jsonl-prompt-completion-v1",sources:dataset.examples.map(x=>x.provenance),createdAt:new Date().toISOString(),trainingStatus:"exported_only_experimental_training_not_started"};
 await writeFile(path.join(dir,"examples.jsonl"),dataset.jsonl,{flag:"wx"});
 await writeFile(path.join(dir,"manifest.json"),JSON.stringify(manifest,null,2)+"\n",{flag:"wx"});
 return {directory:dir,...manifest};
}
