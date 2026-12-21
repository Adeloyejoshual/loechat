import dotenv from "dotenv";
import pg from "pg";
import { securePgConfig, validateKnowledgeTestTargets } from "./knowledgeTestSafety.js";
dotenv.config();dotenv.config({path:process.env.KNOWLEDGE_TEST_ENV_FILE||".env.knowledge-test"});
const url=process.env.KNOWLEDGE_TEST_DATABASE_URL, productionUrl=process.env.DATABASE_URL;
const target=validateKnowledgeTestTargets(productionUrl,url),name=target.testDb;
const testCa=process.env.KNOWLEDGE_TEST_DATABASE_CA?.trim()||process.env.DATABASE_CA_CERT?.trim();
const pool=new pg.Pool({...securePgConfig(url,testCa),application_name:"loechat-knowledge-test-rollback"});
const productionPool=new pg.Pool({...securePgConfig(productionUrl,process.env.DATABASE_CA_CERT),application_name:"loechat-knowledge-prod-identity-check"});
try {
 const production=await productionPool.query("SELECT current_database() AS name,inet_server_addr()::TEXT AS address,inet_server_port() AS port");
 if(production.rows[0].name!==target.productionDb)throw new Error("Production connection identity mismatch.");
 const client=await pool.connect();
 try {
  const result=await client.query("SELECT current_database() AS name,inet_server_addr()::TEXT AS address,inet_server_port() AS port");
  if(result.rows[0].name!==name) throw new Error("Connected database identity mismatch.");
  if(result.rows[0].address!==production.rows[0].address||result.rows[0].port!==production.rows[0].port)throw new Error("Production and test connections did not resolve to the same PostgreSQL server endpoint.");
  await client.query("BEGIN");
  for(const table of ["knowledge_research_jobs","knowledge_audit_events","knowledge_update_queue","knowledge_record_terms","knowledge_versions","knowledge_records","knowledge_source_policies","knowledge_admins"]) await client.query(`DROP TABLE IF EXISTS loechat.${table}`);
  await client.query("DROP TABLE IF EXISTS loechat.schema_migrations");
  await client.query("COMMIT");
  console.log(`Knowledge migration rolled back in test database ${name}.`);
 } catch(e){await client.query("ROLLBACK").catch(()=>{});throw e;} finally{client.release();}
} finally{await Promise.all([pool.end(),productionPool.end()]);}
