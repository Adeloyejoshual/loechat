import dotenv from "dotenv";
import fs from "node:fs/promises";
import { createHash } from "node:crypto";
import pg from "pg";
import { securePgConfig, validateKnowledgeTestTargets } from "./knowledgeTestSafety.js";
dotenv.config();
dotenv.config({ path: process.env.KNOWLEDGE_TEST_ENV_FILE || ".env.knowledge-test" });
const productionUrl=process.env.DATABASE_URL;
const url = process.env.KNOWLEDGE_TEST_DATABASE_URL;
const target=validateKnowledgeTestTargets(productionUrl,url);
const databaseName=target.testDb;
const testCa=process.env.KNOWLEDGE_TEST_DATABASE_CA?.trim() || process.env.DATABASE_CA_CERT?.trim();
const pool = new pg.Pool({ ...securePgConfig(url,testCa), application_name:"loechat-knowledge-test-migration" });
const productionPool = new pg.Pool({ ...securePgConfig(productionUrl,process.env.DATABASE_CA_CERT), application_name:"loechat-knowledge-prod-identity-check" });
try {
  const productionIdentity=await productionPool.query("SELECT current_database() AS database_name, version() AS database_version, inet_server_addr()::TEXT AS server_address, inet_server_port() AS server_port");
  if(productionIdentity.rows[0].database_name!==target.productionDb) throw new Error("Production connection identity did not match DATABASE_URL.");
  const client = await pool.connect();
  try {
    const identity = await client.query("SELECT current_database() AS database_name, version() AS database_version, inet_server_addr()::TEXT AS server_address, inet_server_port() AS server_port");
    if (identity.rows[0].database_name !== databaseName) throw new Error("Connected database name does not match the test URL.");
    if(identity.rows[0].server_address!==productionIdentity.rows[0].server_address||identity.rows[0].server_port!==productionIdentity.rows[0].server_port) throw new Error("Production and test connections did not resolve to the same PostgreSQL server endpoint.");
    console.log(`Production identity verified read-only: ${productionIdentity.rows[0].database_name}; ${productionIdentity.rows[0].database_version.split("\n")[0]}`);
    console.log(`Test DB detected: ${databaseName}; provider version: ${identity.rows[0].database_version.split("\n")[0]}`);
    await client.query("BEGIN");
    // Build the dedicated test database's application prerequisites only; never run DDL on production.
    const baseSchema=await fs.readFile(new URL("./schema.sql",import.meta.url),"utf8");
    await client.query(baseSchema);
    await client.query("CREATE SCHEMA IF NOT EXISTS loechat");
    await client.query(`CREATE TABLE IF NOT EXISTS loechat.schema_migrations (migration_name VARCHAR(200) PRIMARY KEY, sha256 VARCHAR(64) NOT NULL, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())`);
    const files=(await fs.readdir(new URL("./migrations/",import.meta.url))).filter(file=>/^00[12]_.*\.sql$/.test(file)).sort();
    for(const name of files){
      const sql=await fs.readFile(new URL(`./migrations/${name}`,import.meta.url),"utf8");
      const sha=createHash("sha256").update(sql).digest("hex");
      const existing=await client.query("SELECT sha256 FROM loechat.schema_migrations WHERE migration_name=$1",[name]);
      if(existing.rows[0]) {
        if(existing.rows[0].sha256!==sha) throw new Error(`Applied migration checksum differs for ${name}; refusing to continue.`);
        console.log(`${name} already applied with matching checksum.`);
      } else {
        await client.query(sql);
        await client.query("INSERT INTO loechat.schema_migrations(migration_name,sha256) VALUES($1,$2)",[name,sha]);
        console.log(`${name} applied in transaction.`);
      }
    }
    await client.query("COMMIT");
  } catch(error) { await client.query("ROLLBACK").catch(()=>{}); throw error; }
  finally { client.release(); }
} finally { await Promise.all([pool.end(),productionPool.end()]); }
