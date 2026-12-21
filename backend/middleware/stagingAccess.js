import { timingSafeEqual } from "node:crypto";

const configuredKey = () => process.env.LOECHAT_STAGING_ACCESS_KEY?.trim() || "";

export default function requireStagingAccess(req, res, next) {
  const expected = configuredKey();
  if (expected.length < 32) {
    return res.status(503).json({
      success: false,
      error: "STAGING_ACCESS_NOT_CONFIGURED",
      message: "Private staging access is not configured."
    });
  }

  const supplied = req.get("x-loechat-staging-key") || "";
  const expectedBytes = Buffer.from(expected);
  const suppliedBytes = Buffer.from(supplied);
  if (expectedBytes.length !== suppliedBytes.length || !timingSafeEqual(expectedBytes, suppliedBytes)) {
    return res.status(401).json({
      success: false,
      error: "STAGING_ACCESS_REQUIRED",
      message: "A valid staging access key is required."
    });
  }
  return next();
}
