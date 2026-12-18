import pg from "pg";

const { Pool } = pg;

let pool;

function createDatabasePool() {
  if (pool) return pool;

  const rawConnectionString = process.env.DATABASE_URL;

  if (!rawConnectionString) {
    throw new Error("DATABASE_URL is not configured.");
  }

  // Keep TLS configuration in this file so the supplied CA certificate
  // cannot be silently overridden by SSL query parameters in DATABASE_URL.
  const connectionUrl = new URL(rawConnectionString);
  for (const parameter of ["sslmode", "sslrootcert", "sslcert", "sslkey"]) {
    connectionUrl.searchParams.delete(parameter);
  }

  const caCertificate = process.env.DATABASE_CA_CERT?.replace(/\\n/g, "\n").trim();

  pool = new Pool({
    connectionString: connectionUrl.toString(),
    ssl: {
      rejectUnauthorized: true,
      ...(caCertificate ? { ca: caCertificate } : {})
    },
    max: 10,
    idleTimeoutMillis: 30000,
    connectionTimeoutMillis: 10000,
    application_name: "loechat-ai"
  });

  pool.on("error", (error) => {
    // Do not log connection strings, credentials, or certificate contents.
    console.error("[database] Unexpected idle client error:", error.message);
  });

  return pool;
}

export function getDatabasePool() {
  return createDatabasePool();
}

export async function checkDatabaseConnection() {
  const database = createDatabasePool();
  const result = await database.query("SELECT 1 AS connected");
  return result.rows[0]?.connected === 1;
}

export async function closeDatabaseConnection() {
  if (!pool) return;

  const activePool = pool;
  pool = undefined;
  await activePool.end();
}
