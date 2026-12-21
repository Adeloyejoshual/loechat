import { Router } from "express";
import requireAuth from "../middleware/authMiddleware.js";
import { createRateLimiter } from "../middleware/rateLimit.js";
import { generateChatResponse } from "../controllers/aiController.js";

const router = Router();
const generationRateLimit = createRateLimiter({
  limit: 8,
  windowMs: 60 * 1000,
  key: req => req.auth?.user?.id || req.ip || "unknown",
  code: "GENERATION_RATE_LIMIT",
  message: "Too many generation requests. Please wait a minute and try again."
});
router.use(requireAuth);
router.post("/conversations/:conversationId", generationRateLimit, generateChatResponse);
export default router;
