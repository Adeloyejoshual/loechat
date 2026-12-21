import test from "node:test";
import assert from "node:assert/strict";
import { buildKnowledgeDataset } from "./knowledgeDataset.js";
const row=(x={})=>({record_id:"r1",version_id:"v1",version_number:1,original_question:"What is Lagos?",concise_summary:"Lagos is a large city.",content_hash:"abc",source_url:"https://source.example",source_license:"CC0",usage_permission:"training_allowed",training_eligible:true,policy_training_allowed:true,...x});
test("dataset builder deduplicates and keeps provenance only for explicitly permitted material",()=>{
 const result=buildKnowledgeDataset([row(),row({record_id:"r2",version_id:"v2"}),row({record_id:"r3",usage_permission:"storage_allowed"}),row({record_id:"r4",policy_training_allowed:false})]);
 assert.equal(result.count,1);assert.equal(JSON.parse(result.jsonl).provenance.recordId,"r1");assert.match(result.sha256,/^[a-f0-9]{64}$/);
});
test("dataset builder rejects noneligible version",()=>assert.equal(buildKnowledgeDataset([row({training_eligible:false})]).count,0));
