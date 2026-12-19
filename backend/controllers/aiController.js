import { getDatabasePool } from "../config/database.js";
import { generateWithLoeLM } from "../services/aiService.js";

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const MAX_MESSAGE_LENGTH = 12000;
const MAX_MODEL_INPUT_LENGTH = 3000;

function validUuid(value) {
  return typeof value === "string" && UUID_PATTERN.test(value);
}

function buildModelContext(history, currentMessage) {
  const safeHistory = Array.isArray(history)
    ? history
        .filter(item =>
          item &&
          (item.role === "user" || item.role === "assistant") &&
          typeof item.content === "string"
        )
        .slice(-6)
        .map(item => ({ role: item.role, content: item.content.slice(0, 700) }))
    : [];

  const messages = [...safeHistory, { role: "user", content: currentMessage }];
  const prompt = [
    ...messages.map(item => `${item.role === "user" ? "User" : "Assistant"}: ${item.content}`),
    "Assistant:"
  ].join("\n").slice(-MAX_MODEL_INPUT_LENGTH);
  return { prompt, messages };
}

export async function generateChatResponse(req, res, next) {
  const conversationId = req.params.conversationId;
  const content = typeof req.body?.content === "string" ? req.body.content.trim() : "";

  if (!validUuid(conversationId)) {
    return res.status(400).json({
      success: false,
      error: "INVALID_CONVERSATION_ID",
      message: "The conversation ID is invalid."
    });
  }

  if (!content) {
    return res.status(400).json({
      success: false,
      error: "EMPTY_MESSAGE",
      message: "Please enter a message."
    });
  }

  if (content.length > MAX_MESSAGE_LENGTH) {
    return res.status(413).json({
      success: false,
      error: "MESSAGE_TOO_LONG",
      message: "Messages cannot exceed 12,000 characters."
    });
  }

  try {
    const generated = await generateWithLoeLM(
      buildModelContext(req.body?.history, content)
    );
    const assistantText = generated.text ||
      "LoeLM did not generate any text. This early model is still being trained.";

    const client = await getDatabasePool().connect();

    try {
      await client.query("BEGIN");

      const conversationResult = await client.query(
        "SELECT id, title FROM loechat.conversations " +
        "WHERE id = $1 AND user_id = $2 AND is_archived = false FOR UPDATE",
        [conversationId, req.auth.user.id]
      );

      const conversation = conversationResult.rows[0];
      if (!conversation) {
        await client.query("ROLLBACK");
        return res.status(404).json({
          success: false,
          error: "CONVERSATION_NOT_FOUND",
          message: "This conversation could not be found."
        });
      }

      const userResult = await client.query(
        "INSERT INTO loechat.messages (conversation_id, user_id, role, content) " +
        "VALUES ($1, $2, 'user', $3) RETURNING id, role, content, created_at",
        [conversationId, req.auth.user.id, content]
      );

      const assistantResult = await client.query(
        "INSERT INTO loechat.messages (conversation_id, user_id, role, content) " +
        "VALUES ($1, $2, 'assistant', $3) RETURNING id, role, content, created_at",
        [conversationId, req.auth.user.id, assistantText]
      );

      const nextTitle = conversation.title === "New chat"
        ? content.replace(/\s+/g, " ").slice(0, 80)
        : conversation.title;

      await client.query(
        "UPDATE loechat.conversations SET title = $1, updated_at = now() " +
        "WHERE id = $2 AND user_id = $3",
        [nextTitle || "New chat", conversationId, req.auth.user.id]
      );

      await client.query("COMMIT");

      return res.status(201).json({
        success: true,
        model: generated.model,
        userMessage: userResult.rows[0],
        assistantMessage: assistantResult.rows[0],
        conversation: {
          id: conversationId,
          title: nextTitle || "New chat"
        }
      });
    } catch (error) {
      await client.query("ROLLBACK").catch(() => {});
      throw error;
    } finally {
      client.release();
    }
  } catch (error) {
    return next(error);
  }
}
