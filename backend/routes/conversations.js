import { Router } from "express";
import requireAuth from "../middleware/authMiddleware.js";
import {
  listConversations,
  createConversation,
  listMessages,
  createUserMessage,
  archiveConversation
} from "../controllers/conversationController.js";

const router = Router();

router.use(requireAuth);

router.get("/", listConversations);
router.post("/", createConversation);
router.get("/:conversationId/messages", listMessages);
router.post("/:conversationId/messages", createUserMessage);
router.delete("/:conversationId", archiveConversation);

export default router;
