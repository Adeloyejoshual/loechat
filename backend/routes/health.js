import { Router } from "express";
import { checkDatabaseConnection } from "../config/database.js";

const router = Router();

// GET /api/health
// Checks the API process and its CockroachDB connection.
router.get("/", async (req, res) => {
  let databaseConnected = false;

  try {
    databaseConnected = await checkDatabaseConnection();

    return res.status(200).json({
      success: true,
      service: "LoeChat AI",
      status: "healthy",
      checks: {
        api: "healthy",
        database: "connected"
      },
      timestamp: new Date().toISOString()
    });
  } catch (error) {
    // Keep credentials, connection strings, and provider details out of
    // the public health response. Detailed errors stay in server logs.
    console.error("[health] Database health check failed:", error.message);

    return res.status(503).json({
      success: false,
      service: "LoeChat AI",
      status: "degraded",
      checks: {
        api: "healthy",
        database: databaseConnected ? "connected" : "unavailable"
      },
      error: "DATABASE_UNAVAILABLE",
      message: "The database connection is not available.",
      timestamp: new Date().toISOString()
    });
  }
});

export default router;
