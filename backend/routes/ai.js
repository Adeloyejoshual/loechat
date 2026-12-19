import { Router } from "express";
import requireAuth from "../middleware/authMiddleware.js";
import { generateChatResponse } from "../controllers/aiController.js";

const router = Router();
router.use(requireAuth);
router.post("/conversations/:conversationId", generateChatResponse);
export default router;
