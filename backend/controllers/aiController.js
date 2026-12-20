import { getDatabasePool } from "../config/database.js";
import { generateWithLoeLM } from "../services/aiService.js";
import { getBuiltInReply } from "../services/replies/builtinReplies.js";
import { assessGeneratedText } from "../services/outputQuality.js";

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const MAX_MESSAGE_LENGTH = 12000;
const MAX_MODEL_INPUT_LENGTH = 3000;

function validUuid(value) {
  return typeof value === "string" && UUID_PATTERN.test(value);
}

function buildPrompt(history, currentMessage) {
  const safeHistory = Array.isArray(history)
    ? history
        .filter(item =>
          item &&
          (item.role === "user" || item.role === "assistant") &&
          typeof item.content === "string"
        )
        .slice(-6)
        .map(item =>
          (item.role === "user" ? "User: " : "Assistant: ") +
          item.content.slice(0, 700)
        )
    : [];

  safeHistory.push("User: " + currentMessage);
  safeHistory.push("Assistant:");
  return safeHistory.join("\n").slice(-MAX_MODEL_INPUT_LENGTH);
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
    const builtInReply = getBuiltInReply(content);
    const generated = builtInReply || await generateWithLoeLM(buildPrompt(req.body?.history, content));
    const generatedText = generated.text?.trim() || "";
    const quality = assessGeneratedText(generatedText);
    const responseCheck = builtInReply
      ? {
          status: "template-response",
          reason: "recognized greeting; built-in reply used",
          checkedAt: new Date().toISOString(),
          scope: "A fixed greeting response was used; LoeLM was not called."
        }
      : {
          status: quality.degenerate ? "degraded" : "basic-check-passed",
          reason: quality.reason,
          checkedAt: new Date().toISOString(),
          scope: "repetition smoke check only; not factuality, safety, or full conversation evaluation"
        };
    const assistantText = quality.degenerate
      ? "I’m sorry—LoeChat’s current model produced an incoherent response. This research model is not ready for reliable chat yet. Please try again later."
      : generatedText;
    if (quality.degenerate) {
      console.warn(
        `[model-quality] Suppressed ${quality.reason} response from ${generated.model || "LoeLM"} ` +
        `(tokens=${quality.tokenCount}, unique=${quality.uniqueShare.toFixed(2)}, ` +
        `dominant=${quality.dominantShare.toFixed(2)}, adjacent-repeat=${quality.adjacentRepeatShare.toFixed(2)}).`
      );
    }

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
        responseCheck,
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
