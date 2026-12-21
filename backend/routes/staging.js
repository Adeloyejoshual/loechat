import { Router } from "express";
import { generateWithLoeLM } from "../services/aiService.js";
import { assessGeneratedText } from "../services/outputQuality.js";
import requireStagingAccess from "../middleware/stagingAccess.js";

const router = Router();
const buckets = new Map();
const LIMIT_PER_MINUTE = 12;
let inFlight = 0;
const MAX_IN_FLIGHT = 2;

function rateLimit(req, res, next) {
  const now = Date.now();
  const key = req.ip || req.socket.remoteAddress || "unknown";
  const current = buckets.get(key) || { start: now, count: 0 };
  if (now - current.start >= 60_000) {
    current.start = now;
    current.count = 0;
  }
  current.count += 1;
  buckets.set(key, current);
  if (buckets.size > 2000) {
    for (const [ip, bucket] of buckets) if (now - bucket.start > 120_000) buckets.delete(ip);
  }
  if (current.count > LIMIT_PER_MINUTE) {
    return res.status(429).json({ success: false, error: "STAGING_RATE_LIMIT", message: "Staging allows at most 12 generation requests per minute per client." });
  }
  next();
}

function composePrompt(history, content) {
  const turns = Array.isArray(history)
    ? history.filter(item => item && ["user", "assistant"].includes(item.role) && typeof item.content === "string")
      .slice(-6).map(item => `${item.role === "user" ? "User" : "Assistant"}: ${item.content.slice(0, 500)}`)
    : [];
  turns.push(`User: ${content}`);
  turns.push("Assistant:");
  return turns.join("\n").slice(-3000);
}

router.get("/health", async (_req, res) => {
  const url = process.env.AI_MODEL_URL?.trim();
  if (!url) return res.status(503).json({ success: false, status: "model_not_configured" });
  try {
    const response = await fetch(`${url.replace(/\/+$/, "")}/health`, { signal: AbortSignal.timeout(5000) });
    const modelHealth = await response.json();
    return res.status(response.ok && modelHealth.success ? 200 : 503).json({
      success: response.ok && modelHealth.success,
      status: response.ok && modelHealth.success ? "ready" : "model_not_ready",
      stage: "private-experimental",
      model: modelHealth
    });
  } catch {
    return res.status(503).json({ success: false, status: "model_unreachable", stage: "private-experimental" });
  }
});

router.post("/generate", requireStagingAccess, rateLimit, async (req, res) => {
  const content = typeof req.body?.content === "string" ? req.body.content.trim() : "";
  if (!content) return res.status(400).json({ success: false, error: "EMPTY_MESSAGE", message: "Enter a message to test LoeLM." });
  if (content.length > 1200) return res.status(413).json({ success: false, error: "MESSAGE_TOO_LONG", message: "Staging test messages are limited to 1,200 characters." });
  if (inFlight >= MAX_IN_FLIGHT) return res.status(429).json({ success: false, error: "STAGING_BUSY", message: "The staging model is busy; retry shortly." });
  inFlight += 1;
  try {
    const generated = await generateWithLoeLM(composePrompt(req.body?.history, content));
    const check = assessGeneratedText(generated.text);
    const modelDiagnostics = generated.diagnostics;
    const signals = [...new Set([
      ...check.signals,
      ...(Array.isArray(modelDiagnostics?.signals) ? modelDiagnostics.signals : [])
    ])];
    const degraded = check.degenerate || modelDiagnostics?.reliability_status === "flagged";
    return res.status(200).json({
      success: true,
      source: "model-generated",
      model: generated.model,
      experimentLabel: generated.experimentLabel,
      checkpointSha256: generated.checkpointSha256,
      text: generated.text,
      generatedTokens: generated.generatedTokens,
      responseCheck: {
        status: degraded ? "degraded" : "basic-check-passed",
        reason: signals[0] || check.reason,
        signals,
        metrics: {
          wordCount: check.tokenCount,
          uniqueWordShare: check.uniqueShare,
          dominantWordShare: check.dominantShare,
          adjacentRepeatShare: check.adjacentRepeatShare,
          repeatedTrigramShare: check.repeatedTrigramShare,
          possiblePrefixFragmentPairs: check.possiblePrefixFragmentPairs,
          replacementCharacterCount: check.replacementCharacterCount
        },
        modelIdentity: {
          model: generated.model || "LoeLM",
          experimentLabel: generated.experimentLabel || null,
          checkpointSha256: generated.checkpointSha256 || null
        },
        generation: modelDiagnostics?.generation || null,
        modelDiagnostics: modelDiagnostics || null,
        checkedAt: new Date().toISOString(),
        scope: "Mechanical smoke check only; cannot assess meaning, factuality, safety, or overall reliability. Raw model text is still shown in private staging."
      }
    });
  } catch (error) {
    const status = error.status || 503;
    return res.status(status).json({ success: false, error: "MODEL_GENERATION_FAILED", message: error.message || "The staging model did not return a response." });
  } finally {
    inFlight -= 1;
  }
});

export default router;
