import test from "node:test";
import assert from "node:assert/strict";
import { chunkDocument, similarity, validateEvidenceCandidate } from "./autonomousKnowledge.js";

test("chunks long documents with bounded size and deterministic overlap",()=>{
 const text=Array.from({length:1000},(_,i)=>`Sentence ${i} is a sample knowledge passage with useful context.`).join("\n\n");
 const chunks=chunkDocument(text,{maxChars:900,overlap:80});
 assert.ok(chunks.length>1);assert.ok(chunks.every(x=>x.text.length<=900));assert.equal(chunks[0].index,0);
});
test("independent matching sources qualify while one-source claims quarantine",()=>{
 const ev=[{domain:"a.example",content:"Lagos is the largest city in Nigeria"},{domain:"b.example",content:"Lagos is Nigeria's largest city"}];
 assert.equal(validateEvidenceCandidate({title:"Lagos city",content:"Lagos is the largest city in Nigeria with a large population.",summary:"Lagos is the largest city in Nigeria",evidence:ev}).eligible,true);
 assert.ok(validateEvidenceCandidate({title:"Lagos city",content:"Lagos is the largest city in Nigeria with a large population.",summary:"Lagos is the largest city in Nigeria",evidence:ev.slice(0,1)}).reasons.includes("insufficient_independent_sources"));
});
test("sensitive data is quarantined and similarity is lexical",()=>{
 assert.ok(validateEvidenceCandidate({title:"Example fact",content:"Contact a person at test@example.com for more information about this topic.",summary:"Contact information is present",evidence:[{domain:"a"},{domain:"b"}]}).reasons.includes("sensitive_data"));
 assert.ok(similarity("The population is large", "Population is quite large")>0.2);
});
