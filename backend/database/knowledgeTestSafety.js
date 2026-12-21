export function validateKnowledgeTestTargets(productionUrl, testUrl) {
  if (!productionUrl || !testUrl) throw new Error("Both DATABASE_URL and KNOWLEDGE_TEST_DATABASE_URL are required.");
  let production, test;
  try { production = new URL(productionUrl); test = new URL(testUrl); }
  catch { throw new Error("Both database URLs must be valid PostgreSQL URLs."); }
  if (!["postgres:", "postgresql:"].includes(production.protocol) || !["postgres:", "postgresql:"].includes(test.protocol)) throw new Error("Only PostgreSQL URLs are supported.");
  const productionDb = decodeURIComponent(production.pathname.replace(/^\//, ""));
  const testDb = decodeURIComponent(test.pathname.replace(/^\//, ""));
  if (testDb !== "loelm_test") throw new Error("KNOWLEDGE_TEST_DATABASE_URL must target the separate database named loelm_test.");
  if (productionDb === testDb || production.href === test.href) throw new Error("Refusing test operation: test URL points at the production database.");
  const productionPort = production.port || "5432";
  const testPort = test.port || "5432";
  if (production.hostname.toLowerCase() !== test.hostname.toLowerCase() || productionPort !== testPort) throw new Error("Production and knowledge-test URLs must use the same PostgreSQL server host and port.");
  return { productionDb, testDb, host: test.hostname, port: testPort };
}

export function securePgConfig(connectionString, caCertificate) {
  const parsed = new URL(connectionString);
  for (const key of ["sslmode", "sslrootcert", "sslcert", "sslkey"]) parsed.searchParams.delete(key);
  return {
    connectionString: parsed.toString(),
    ssl: { rejectUnauthorized: true, ...(caCertificate?.trim() ? { ca: caCertificate.replace(/\\n/g, "\n").trim() } : {}) },
    connectionTimeoutMillis: 10000,
    max: 1
  };
}
