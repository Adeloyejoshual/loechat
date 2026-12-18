import { getDatabasePool } from "../config/database.js";

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const MAX_MESSAGE_LENGTH = 12000;

function isValidId(value) {
  return typeof value === "string" && UUID_PATTERN.test(value);
}

function parseLimit(value, fallback = 30, maximum = 100) {
  const parsed = Number.parseInt(value, 10);
  if (!Number.isInteger(parsed) || parsed < 1) return fallback;
  return Math.min(parsed, maximum);
}

export async function listConversations(req, res, next) {
  try {
    const limit = parseLimit(req.query.limit, 30, 100);
    const offset = Math.max(0, Number.parseInt(req.query.offset, 10) || 0);

    const result = await getDatabasePool().query(
      `SELECT
         conversations.id,
         conversations.title,
         conversations.created_at,
         conversations.updated_at,
         (
           SELECT messages.content
           FROM loechat.messages AS messages
           WHERE messages.conversation_id = conversations.id
             AND messages.role IN ('user', 'assistant')
           ORDER BY messages.created_at DESC, messages.id DESC
           LIMIT 1
         ) AS last_message
       FROM loechat.conversations AS conversations
       WHERE conversations.user_id = $1
         AND conversations.is_archived = false
       ORDER BY conversations.updated_at DESC, conversations.id DESC
       LIMIT $2 OFFSET $3`,
      [req.auth.user.id, limit, offset]
    );

    return res.json({
      success: true,
      conversations: result.rows,
      pagination: { limit, offset, hasMore: result.rows.length === limit }
    });
  } catch (error) {
    return next(error);
  }
}

export async function createConversation(req, res, next) {
  const requestedTitle = typeof req.body?.title === "string"
    ? req.body.title.trim()
    : "";
  const title = requestedTitle
    ? requestedTitle.slice(0, 200)
    : "New chat";

  try {
    const result = await getDatabasePool().query(
      `INSERT INTO loechat.conversations (user_id, title)
       VALUES ($1, $2)
       RETURNING id, title, created_at, updated_at`,
      [req.auth.user.id, title]
    );

    return res.status(201).json({
      success: true,
      conversation: result.rows[0]
    });
  } catch (error) {
    return next(error);
  }
}

export async function listMessages(req, res, next) {
  const { conversationId } = req.params;

  if (!isValidId(conversationId)) {
    return res.status(400).json({
      success: false,
      error: "INVALID_CONVERSATION_ID",
      message: "The conversation ID is invalid."
    });
  }

  try {
    const database = getDatabasePool();
    const conversation = await database.query(
      `SELECT id, title, created_at, updated_at
       FROM loechat.conversations
       WHERE id = $1 AND user_id = $2 AND is_archived = false
       LIMIT 1`,
      [conversationId, req.auth.user.id]
    );

    if (!conversation.rows[0]) {
      return res.status(404).json({
        success: false,
        error: "CONVERSATION_NOT_FOUND",
        message: "This conversation could not be found."
      });
    }

    const messages = await database.query(
      `SELECT id, role, content, created_at
       FROM loechat.messages
       WHERE conversation_id = $1 AND user_id = $2
         AND role IN ('user', 'assistant')
       ORDER BY created_at ASC, id ASC`,
      [conversationId, req.auth.user.id]
    );

    return res.json({
      success: true,
      conversation: conversation.rows[0],
      messages: messages.rows
    });
  } catch (error) {
    return next(error);
  }
}

export async function createUserMessage(req, res, next) {
  const { conversationId } = req.params;
  const content = typeof req.body?.content === "string"
    ? req.body.content.trim()
    : "";

  if (!isValidId(conversationId)) {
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

  const database = getDatabasePool();
  let client;

  try {
    client = await database.connect();
    await client.query("BEGIN");

    const conversationResult = await client.query(
      `SELECT id, title
       FROM loechat.conversations
       WHERE id = $1 AND user_id = $2 AND is_archived = false
       FOR UPDATE`,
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

    const inserted = await client.query(
      `INSERT INTO loechat.messages (conversation_id, user_id, role, content)
       VALUES ($1, $2, 'user', $3)
       RETURNING id, role, content, created_at`,
      [conversationId, req.auth.user.id, content]
    );

    const nextTitle = conversation.title === "New chat"
      ? content.replace(/\\s+/g, " ").slice(0, 80)
      : conversation.title;

    await client.query(
      `UPDATE loechat.conversations
       SET title = $1, updated_at = now()
       WHERE id = $2 AND user_id = $3`,
      [nextTitle || "New chat", conversationId, req.auth.user.id]
    );

    await client.query("COMMIT");

    return res.status(201).json({
      success: true,
      message: inserted.rows[0],
      conversation: {
        id: conversationId,
        title: nextTitle || "New chat"
      }
    });
  } catch (error) {
    if (client) await client.query("ROLLBACK").catch(() => {});
    return next(error);
  } finally {
    client?.release();
  }
}

// This server-side helper is for saving LoeChat's generated reply after
// the AI model is connected. It is deliberately not exposed as a public route.
export async function saveAssistantMessage({ conversationId, userId, content }) {
  if (!isValidId(conversationId) || !isValidId(userId)) {
    throw new Error("A valid conversation ID and user ID are required.");
  }

  if (typeof content !== "string" || !content.trim() || content.length > MAX_MESSAGE_LENGTH) {
    throw new Error("Assistant message content is invalid.");
  }

  const database = getDatabasePool();
  let client;

  try {
    client = await database.connect();
    await client.query("BEGIN");

    const ownedConversation = await client.query(
      `SELECT id
       FROM loechat.conversations
       WHERE id = $1 AND user_id = $2 AND is_archived = false
       FOR UPDATE`,
      [conversationId, userId]
    );

    if (!ownedConversation.rows[0]) {
      throw new Error("Conversation not found for this user.");
    }

    const inserted = await client.query(
      `INSERT INTO loechat.messages (conversation_id, user_id, role, content)
       VALUES ($1, $2, 'assistant', $3)
       RETURNING id, role, content, created_at`,
      [conversationId, userId, content.trim()]
    );

    await client.query(
      `UPDATE loechat.conversations
       SET updated_at = now()
       WHERE id = $1 AND user_id = $2`,
      [conversationId, userId]
    );

    await client.query("COMMIT");
    return inserted.rows[0];
  } catch (error) {
    if (client) await client.query("ROLLBACK").catch(() => {});
    throw error;
  } finally {
    client?.release();
  }
}

export async function archiveConversation(req, res, next) {
  const { conversationId } = req.params;

  if (!isValidId(conversationId)) {
    return res.status(400).json({
      success: false,
      error: "INVALID_CONVERSATION_ID",
      message: "The conversation ID is invalid."
    });
  }

  try {
    const result = await getDatabasePool().query(
      `UPDATE loechat.conversations
       SET is_archived = true, updated_at = now()
       WHERE id = $1 AND user_id = $2 AND is_archived = false
       RETURNING id`,
      [conversationId, req.auth.user.id]
    );

    if (!result.rows[0]) {
      return res.status(404).json({
        success: false,
        error: "CONVERSATION_NOT_FOUND",
        message: "This conversation could not be found."
      });
    }

    return res.json({
      success: true,
      message: "Conversation archived."
    });
  } catch (error) {
    return next(error);
  }
}
