import { createHash } from "node:crypto";
import { getDatabasePool } from "../config/database.js";

export default async function requireAuth(req, res, next) {
  const authorization = req.get("authorization") || "";
  const match = authorization.match(/^Bearer\s+([A-Za-z0-9_-]{40,})$/);

  if (!match) {
    return res.status(401).json({
      success: false,
      error: "AUTHENTICATION_REQUIRED",
      message: "Please sign in to continue."
    });
  }

  const tokenHash = createHash("sha256").update(match[1]).digest("hex");

  try {
    const result = await getDatabasePool().query(
      `SELECT
         sessions.id AS session_id,
         users.id AS user_id,
         users.name,
         users.email,
         users.account_status
       FROM loechat.auth_sessions AS sessions
       INNER JOIN loechat.users AS users ON users.id = sessions.user_id
       WHERE sessions.token_hash = $1
         AND sessions.revoked_at IS NULL
         AND sessions.expires_at > now()
       LIMIT 1`,
      [tokenHash]
    );

    const row = result.rows[0];

    if (!row || row.account_status !== "active") {
      return res.status(401).json({
        success: false,
        error: "INVALID_OR_EXPIRED_SESSION",
        message: "Your session is invalid or has expired. Please sign in again."
      });
    }

    req.auth = {
      sessionId: row.session_id,
      user: {
        id: row.user_id,
        name: row.name,
        email: row.email
      }
    };

    getDatabasePool().query(
      "UPDATE loechat.auth_sessions SET last_used_at = now() WHERE id = $1",
      [row.session_id]
    ).catch(error => {
      console.error("[auth] Could not update session activity:", error.message);
    });

    return next();
  } catch (error) {
    return next(error);
  }
}
