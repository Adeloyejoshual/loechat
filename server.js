
import express from "express";
import cors from "cors";
import dotenv from "dotenv";
import path from "node:path";
import { fileURLToPath } from "node:url";
import fs from "node:fs";

dotenv.config();

const app = express();
const PORT = process.env.PORT || 3000;

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const frontendPath = path.join(__dirname, "dist");

app.use(cors());
app.use(express.json({ limit: "2mb" }));

// API: Application information
app.get("/api", (req, res) => {
  res.json({
    success: true,
    name: "LoeChat AI",
    version: "1.2.0",
    status: "online"
  });
});

// API: Health check
app.get("/api/health", (req, res) => {
  res.json({
    success: true,
    service: "LoeChat AI",
    status: "healthy",
    timestamp: new Date().toISOString()
  });
});

// API: AI model status
app.get("/api/ai/status", (req, res) => {
  res.json({
    success: true,
    configured: Boolean(process.env.AI_MODEL_URL),
    model: process.env.AI_MODEL || null,
    status: process.env.AI_MODEL_URL
      ? "configuration_present"
      : "not_configured"
  });
});

// API: Chat
app.post("/api/chat", (req, res) => {
  const { message } = req.body || {};

  if (typeof message !== "string" || !message.trim()) {
    return res.status(400).json({
      success: false,
      error: "INVALID_MESSAGE",
      message: "Please enter a valid message."
    });
  }

  if (message.length > 12000) {
    return res.status(413).json({
      success: false,
      error: "MESSAGE_TOO_LONG",
      message: "Message is too long."
    });
  }

  if (!process.env.AI_MODEL_URL) {
    return res.status(503).json({
      success: false,
      error: "AI_MODEL_NOT_CONFIGURED",
      message: "The LoeChat AI model has not been connected yet."
    });
  }

  return res.status(501).json({
    success: false,
    error: "MODEL_CONNECTION_PENDING",
    message: "AI model integration is not implemented yet."
  });
});

// API: Unknown endpoint
app.use("/api", (req, res) => {
  res.status(404).json({
    success: false,
    error: "API_ROUTE_NOT_FOUND"
  });
});

// Serve React production build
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

// Global error handler
app.use((err, req, res, next) => {
  console.error("LoeChat server error:", err);

  res.status(err.status || 500).json({
    success: false,
    error: "INTERNAL_SERVER_ERROR",
    message: "An unexpected server error occurred."
  });
});

app.listen(PORT, "0.0.0.0", () => {
  console.log(`LoeChat AI running on port ${PORT}`);
  console.log(`Frontend build: ${fs.existsSync(frontendPath) ? "available" : "not found"}`);
});
