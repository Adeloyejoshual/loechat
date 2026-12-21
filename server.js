import express from "express";
import cors from "cors";
import dotenv from "dotenv";
import path from "node:path";
import { fileURLToPath } from "node:url";
import fs from "node:fs";
import healthRoutes from "./backend/routes/health.js";
import authRoutes from "./backend/routes/auth.js";
import conversationRoutes from "./backend/routes/conversations.js";
import aiRoutes from "./backend/routes/ai.js";
import stagingRoutes from "./backend/routes/staging.js";
import knowledgeRoutes from "./backend/routes/knowledge.js";
import errorHandler from "./backend/middleware/errorHandler.js";
import { isWebSearchConfigured } from "./backend/services/webSearchService.js";
import { startKnowledgeAutonomyWorker } from "./backend/services/knowledgeAutonomyWorker.js";

dotenv.config();

const app = express();
const PORT = process.env.PORT || 3000;
const trustProxyHops = Number(process.env.TRUST_PROXY_HOPS || 0);
if (!Number.isInteger(trustProxyHops) || trustProxyHops < 0 || trustProxyHops > 5) {
  throw new Error("TRUST_PROXY_HOPS must be an integer from 0 to 5.");
}
if (trustProxyHops > 0) app.set("trust proxy", trustProxyHops);

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const frontendPath = path.join(__dirname, "dist");

if (process.env.LOECHAT_STAGING_MODE === "1") {
  // Same-origin app/API only during staging; avoid wildcard CORS on the experimental route.
  app.use(cors({ origin: false }));
} else {
  const allowedOrigins = new Set([
    process.env.RENDER_EXTERNAL_URL,
    ...(process.env.CORS_ORIGINS || "").split(",").map(origin => origin.trim())
  ].filter(Boolean).map(origin => origin.replace(/\/$/, "")));
  app.use(cors({
    origin(origin, callback) {
      // Non-browser clients do not send Origin; browser calls must be same-origin
      // or explicitly listed in CORS_ORIGINS (Render URL is included automatically).
      if (!origin || allowedOrigins.has(origin.replace(/\/$/, ""))) return callback(null, true);
      return callback(new Error("Origin is not allowed by CORS."));
    }
  }));
}
app.use(express.json({ limit: "2mb" }));

app.get("/api", (req, res) => {
  res.json({
    success: true,
    name: "LoeChat AI",
    version: "1.2.0",
    status: "online"
  });
});

app.use("/api/health", healthRoutes);
app.use("/api/auth", authRoutes);
app.use("/api/conversations", conversationRoutes);
app.use("/api/knowledge", knowledgeRoutes);

app.get("/api/ai/status", (req, res) => {
  res.json({
    success: true,
    configured: Boolean(process.env.AI_MODEL_URL && process.env.AI_MODEL_API_KEY),
    model: process.env.AI_MODEL || null,
    webSearchConfigured: isWebSearchConfigured(),
    webSearchProvider: isWebSearchConfigured() ? "Tavily Search" : null,
    status: process.env.AI_MODEL_URL && process.env.AI_MODEL_API_KEY
      ? "configuration_present"
      : "not_configured"
  });
});

// Authenticated chat requests are handled by the LoeLM-backed route.
app.use("/api/ai", aiRoutes);

// Enabled only by an explicit staging environment flag; this route never writes
// messages to PostgreSQL and returns the model's unaltered generated text.
if (process.env.LOECHAT_STAGING_MODE === "1") {
  app.use("/api/staging", stagingRoutes);
}

app.use("/api", (req, res) => {
  res.status(404).json({
    success: false,
    error: "API_ROUTE_NOT_FOUND"
  });
});

if (fs.existsSync(frontendPath)) {
  app.use(express.static(frontendPath));
  app.get("*", (req, res) => {
    res.sendFile(path.join(frontendPath, "index.html"));
  });
} else {
  app.get("/", (req, res) => {
    res.status(503).json({
      success: false,
      message: "LoeChat frontend has not been built yet."
    });
  });
}

app.use(errorHandler);

app.listen(PORT, "0.0.0.0", () => {
  console.log(`LoeChat AI running on port ${PORT}`);
  if (startKnowledgeAutonomyWorker()) console.log("Knowledge autonomy worker enabled.");
  console.log(`Frontend build: ${fs.existsSync(frontendPath) ? "available" : "not found"}`);
});
