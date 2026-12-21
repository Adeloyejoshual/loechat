import test from "node:test";
import assert from "node:assert/strict";
import dotenv from "dotenv";
import pg from "pg";
import { securePgConfig, validateKnowledgeTestTargets } from "./knowledgeTestSafety.js";
dotenv.config();dotenv.config({path:process.env.KNOWLEDGE_TEST_ENV_FILE||".env.knowledge-test"});
const productionUrl=process.env.DATABASE_URL,testUrl=process.env.KNOWLEDGE_TEST_DATABASE_URL;
const missing=[!productionUrl&&"DATABASE_URL",!testUrl&&"KNOWLEDGE_TEST_DATABASE_URL"].filter(Boolean);
test("knowledge DB integration: verify both secure connections, target only loelm_test",{skip:missing.length?`Missing ${missing.join(" and ")}; real DB integration not run`:false},async()=>{
 const target=validateKnowledgeTestTargets(productionUrl,testUrl);
 const productionPool=new pg.Pool({...securePgConfig(productionUrl,process.env.DATABASE_CA_CERT),application_name:"loechat-knowledge-prod-readonly-test"});
 const testCa=process.env.KNOWLEDGE_TEST_DATABASE_CA?.trim()||process.env.DATABASE_CA_CERT?.trim();
 const testPool=new pg.Pool({...securePgConfig(testUrl,testCa),application_name:"loechat-knowledge-integration-test"});
 try {
  // Production is used for read-only identity verification only. No test SQL/DDL is executed there.
  const production=await productionPool.query("SELECT current_database() AS name,version() AS version,inet_server_addr()::TEXT AS address,inet_server_port() AS port");
  assert.equal(production.rows[0].name,target.productionDb);
  const testDb=await testPool.query("SELECT current_database() AS name,version() AS version,inet_server_addr()::TEXT AS address,inet_server_port() AS port");
  assert.equal(testDb.rows[0].name,"loelm_test");
  assert.equal(testDb.rows[0].address,production.rows[0].address,"production and test connections must reach the same server address");
  assert.equal(testDb.rows[0].port,production.rows[0].port,"production and test connections must reach the same server port");
  console.log(`Verified production DB read-only: ${production.rows[0].name}; ${production.rows[0].version.split("\n")[0]}`);
  console.log(`Verified isolated test DB: ${testDb.rows[0].name}; ${testDb.rows[0].version.split("\n")[0]}`);
  for(const table of ["knowledge_source_policies","knowledge_records","knowledge_versions","knowledge_record_terms","knowledge_update_queue","knowledge_audit_events","knowledge_research_jobs"]) {
   const found=await testPool.query("SELECT to_regclass($1) AS name",[`loechat.${table}`]);
   assert.ok(found.rows[0].name,`missing table ${table}; run test-only migration`);
  }
  const indexes=await testPool.query("SELECT indexname FROM pg_indexes WHERE schemaname='loechat' AND indexname LIKE 'knowledge_%'");
  assert.ok(indexes.rows.length>=7,"expected knowledge lookup, audit and retry indexes");
  const client=await testPool.connect();
  try {
   await client.query("BEGIN");
   await client.query("INSERT INTO loechat.knowledge_source_policies(hostname,source_license,license_evidence_url) VALUES($1,$2,$3)",["rollback-probe.invalid","test","https://example.invalid/license"]);
   await client.query("ROLLBACK");
  } finally {client.release();}
  const rolledBack=await testPool.query("SELECT count(*)::INT AS count FROM loechat.knowledge_source_policies WHERE hostname='rollback-probe.invalid'");
  assert.equal(rolledBack.rows[0].count,0,"test DB transaction rollback should remove probe row");
 } finally {await Promise.all([productionPool.end(),testPool.end()]);}
});
