import {
  createHash,
  randomBytes,
  scrypt as scryptCallback,
  timingSafeEqual
} from "node:crypto";
import { promisify } from "node:util";
import { getDatabasePool } from "../config/database.js";

const scrypt = promisify(scryptCallback);
const SESSION_DURATION_DAYS = 30;

function normalizeEmail(value) {
  return typeof value === "string" ? value.trim().toLowerCase() : "";
}

function hashSessionToken(token) {
  return createHash("sha256").update(token).digest("hex");
}

async function hashPassword(password) {
  const salt = randomBytes(16).toString("hex");
  const derivedKey = await scrypt(password, salt, 64);
  return `scrypt:${salt}:${Buffer.from(derivedKey).toString("hex")}`;
}

async function verifyPassword(password, storedHash) {
  const [algorithm, salt, storedKey] = String(storedHash).split(":");
  if (algorithm !== "scrypt" || !salt || !storedKey) return false;

  const derivedKey = Buffer.from(await scrypt(password, salt, 64));
  const expectedKey = Buffer.from(storedKey, "hex");

  return derivedKey.length === expectedKey.length &&
    timingSafeEqual(derivedKey, expectedKey);
}

async function createSession(client, userId) {
  const token = randomBytes(32).toString("base64url");
  const tokenHash = hashSessionToken(token);

  await client.query(
    `INSERT INTO loechat.auth_sessions (user_id, token_hash, expires_at)
     VALUES ($1, $2, now() + INTERVAL '${SESSION_DURATION_DAYS} days')`,
    [userId, tokenHash]
  );

  return token;
}

export async function register(req, res, next) {
  const name = typeof req.body?.name === "string" ? req.body.name.trim() : "";
  const email = normalizeEmail(req.body?.email);
  const password = req.body?.password;

  if (name.length < 2 || name.length > 120) {
    return res.status(400).json({
      success: false,
      error: "INVALID_NAME",
      message: "Name must be between 2 and 120 characters."
    });
  }

  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || email.length > 320) {
    return res.status(400).json({
      success: false,
      error: "INVALID_EMAIL",
      message: "Enter a valid email address."
    });
  }

  if (typeof password !== "string" || password.length < 10 || password.length > 128) {
    return res.status(400).json({
      success: false,
      error: "INVALID_PASSWORD",
      message: "Password must be between 10 and 128 characters."
    });
  }

  const database = getDatabasePool();
  let client;

  try {
    client = await database.connect();
    await client.query("BEGIN");

    const passwordHash = await hashPassword(password);
    const inserted = await client.query(
      `INSERT INTO loechat.users (name, email, password_hash)
       VALUES ($1, $2, $3)
       RETURNING id, name, email, created_at`,
      [name, email, passwordHash]
    );

    const user = inserted.rows[0];
    const token = await createSession(client, user.id);

    await client.query("COMMIT");

    return res.status(201).json({
      success: true,
      message: "Your LoeChat account has been created.",
      user,
      token,
      tokenType: "Bearer",
      expiresIn: SESSION_DURATION_DAYS * 24 * 60 * 60
    });
  } catch (error) {
    if (client) await client.query("ROLLBACK").catch(() => {});

    if (error.code === "23505") {
      return res.status(409).json({
        success: false,
        error: "EMAIL_ALREADY_REGISTERED",
        message: "An account with this email already exists."
      });
    }

    return next(error);
  } finally {
    client?.release();
  }
}

export async function login(req, res, next) {
  const email = normalizeEmail(req.body?.email);
  const password = req.body?.password;

  if (!email || typeof password !== "string" || !password || password.length > 128 || email.length > 320) {
    return res.status(400).json({
      success: false,
      error: "INVALID_CREDENTIALS",
      message: "Enter your email address and password."
    });
  }

  try {
    const database = getDatabasePool();
    const result = await database.query(
      `SELECT id, name, email, password_hash, account_status
       FROM loechat.users
       WHERE email = $1
       LIMIT 1`,
      [email]
    );

    const user = result.rows[0];
    if (!user || !(await verifyPassword(password, user.password_hash))) {
      return res.status(401).json({
        success: false,
        error: "INVALID_CREDENTIALS",
        message: "Email or password is incorrect."
      });
    }

    if (user.account_status !== "active") {
      return res.status(403).json({
        success: false,
        error: "ACCOUNT_UNAVAILABLE",
        message: "This account is not currently available."
      });
    }

    const token = randomBytes(32).toString("base64url");
    const tokenHash = hashSessionToken(token);

    await database.query(
      `INSERT INTO loechat.auth_sessions (user_id, token_hash, expires_at)
       VALUES ($1, $2, now() + INTERVAL '${SESSION_DURATION_DAYS} days')`,
      [user.id, tokenHash]
    );

    await database.query(
      "UPDATE loechat.users SET last_login_at = now(), updated_at = now() WHERE id = $1",
      [user.id]
    );

    return res.json({
      success: true,
      message: "Login successful.",
      user: { id: user.id, name: user.name, email: user.email },
      token,
      tokenType: "Bearer",
      expiresIn: SESSION_DURATION_DAYS * 24 * 60 * 60
    });
  } catch (error) {
    return next(error);
  }
}

export async function logout(req, res, next) {
  try {
    await getDatabasePool().query(
      "UPDATE loechat.auth_sessions SET revoked_at = now() WHERE id = $1 AND revoked_at IS NULL",
      [req.auth.sessionId]
    );

    return res.json({
      success: true,
      message: "You have been logged out."
    });
  } catch (error) {
    return next(error);
  }
}

export async function getCurrentUser(req, res) {
  return res.json({
    success: true,
    user: req.auth.user
  });
}
