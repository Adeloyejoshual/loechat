const MAX_TRACKED_KEYS = 10_000;

/** Lightweight per-process fixed-window limiter. Set the trusted proxy hop count
 * explicitly when running behind a known reverse proxy so req.ip is client-scoped.
 */
export function createRateLimiter({ limit, windowMs, key = req => req.ip || req.socket?.remoteAddress || "unknown", code = "RATE_LIMITED", message = "Too many requests. Please try again shortly." }) {
  if (!Number.isInteger(limit) || limit < 1 || !Number.isFinite(windowMs) || windowMs < 1) {
    throw new TypeError("Rate limiter requires a positive integer limit and positive windowMs.");
  }
  const buckets = new Map();

  return function rateLimit(req, res, next) {
    const now = Date.now();
    const bucketKey = String(key(req));
    let bucket = buckets.get(bucketKey);
    if (!bucket || now - bucket.startedAt >= windowMs) {
      bucket = { startedAt: now, count: 0 };
      buckets.set(bucketKey, bucket);
    }
    bucket.count += 1;

    if (buckets.size > MAX_TRACKED_KEYS) {
      for (const [trackedKey, tracked] of buckets) {
        if (now - tracked.startedAt >= windowMs) buckets.delete(trackedKey);
      }
      if (buckets.size > MAX_TRACKED_KEYS) buckets.delete(buckets.keys().next().value);
    }

    if (bucket.count > limit) {
      const retryAfter = Math.max(1, Math.ceil((windowMs - (now - bucket.startedAt)) / 1000));
      res.set("Retry-After", String(retryAfter));
      return res.status(429).json({ success: false, error: code, message });
    }
    return next();
  };
}
