import test from "node:test";
import assert from "node:assert/strict";
import { knowledgeTerms, formatKnowledgeContext, isKnowledgeAdmin, isMissingKnowledgeSchema } from "./knowledgeService.js";

test("knowledge terms normalize, remove common terms and deduplicate",()=>{
  assert.deepEqual(knowledgeTerms("Where is Lagos? Lagos is in Nigeria"),["lagos","nigeria"]);
});
test("context is evidence text with source attribution",()=>{
  assert.match(formatKnowledgeContext([{title:"Lagos",concise_summary:"A city",source_url:"https://example.org",}]),/Lagos: A city \(source: https:\/\/example.org\)/);
});
test("pre-migration missing-table errors are eligible for optional retrieval fallback",()=>{
  assert.equal(isMissingKnowledgeSchema({code:"42P01"}),true);
  assert.equal(isMissingKnowledgeSchema({code:"3F000"}),true);
  assert.equal(isMissingKnowledgeSchema({code:"08006"}),false);
});
test("knowledge administrator access is an explicit user-id allowlist",()=>{
  process.env.LOECHAT_KNOWLEDGE_ADMIN_IDS="user-a, user-b";
  assert.equal(isKnowledgeAdmin("user-a"),true);
  assert.equal(isKnowledgeAdmin("user-c"),false);
  delete process.env.LOECHAT_KNOWLEDGE_ADMIN_IDS;
});
