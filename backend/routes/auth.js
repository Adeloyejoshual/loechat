import { Router } from "express";
import {
  register,
  login,
  logout,
  getCurrentUser
} from "../controllers/authController.js";
import requireAuth from "../middleware/authMiddleware.js";
import { createRateLimiter } from "../middleware/rateLimit.js";

const router = Router();
const registerRateLimit = createRateLimiter({
  limit: 5,
  windowMs: 60 * 60 * 1000,
  code: "REGISTRATION_RATE_LIMIT",
  message: "Too many registration attempts. Please try again in an hour."
});
const loginRateLimit = createRateLimiter({
  limit: 10,
  windowMs: 15 * 60 * 1000,
  code: "LOGIN_RATE_LIMIT",
  message: "Too many sign-in attempts. Please try again in 15 minutes."
});

router.post("/register", registerRateLimit, register);
router.post("/login", loginRateLimit, login);
router.post("/logout", requireAuth, logout);
router.get("/me", requireAuth, getCurrentUser);

export default router;
