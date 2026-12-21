import test from "node:test";
import assert from "node:assert/strict";
import { securePgConfig, validateKnowledgeTestTargets } from "./knowledgeTestSafety.js";
const prod="postgresql://user:secret@db.example:5432/loechat?sslmode=verify-full";
test("accepts separate loelm_test database on same PostgreSQL endpoint",()=>{
 assert.equal(validateKnowledgeTestTargets(prod,"postgresql://test:other@db.example:5432/loelm_test").testDb,"loelm_test");
});
test("refuses production target, wrong test database and different server",()=>{
 assert.throws(()=>validateKnowledgeTestTargets(prod,"postgresql://u:p@db.example:5432/loechat"),/loelm_test/);
 assert.throws(()=>validateKnowledgeTestTargets("postgresql://p:s@db.example:5432/loelm_test","postgresql://u:p@db.example:5432/loelm_test"),/production database/);
 assert.throws(()=>validateKnowledgeTestTargets(prod,"postgresql://u:p@db.example:5432/production"),/loelm_test/);
 assert.throws(()=>validateKnowledgeTestTargets(prod,"postgresql://u:p@other.example:5432/loelm_test"),/same PostgreSQL server/);
});
test("TLS certificate validation cannot be disabled",()=>{
 const config=securePgConfig("postgresql://u:p@db.example:5432/loelm_test?sslmode=disable");
 assert.equal(config.ssl.rejectUnauthorized,true);
 assert.equal(new URL(config.connectionString).searchParams.has("sslmode"),false);
});
