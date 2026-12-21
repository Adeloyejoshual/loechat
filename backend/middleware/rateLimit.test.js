import test from "node:test";
import assert from "node:assert/strict";
import { createRateLimiter } from "./rateLimit.js";

function responseHarness() {
  return {
    headers: {},
    statusCode: 200,
    body: null,
    set(name, value) { this.headers[name] = value; return this; },
    status(code) { this.statusCode = code; return this; },
    json(value) { this.body = value; return this; }
  };
}

test("limits requests per key and returns Retry-After after the threshold", () => {
  const limiter = createRateLimiter({ limit: 2, windowMs: 60_000 });
  let nextCalls = 0;
  const next = () => { nextCalls += 1; };
  for (let i = 0; i < 2; i += 1) limiter({ ip: "client-a" }, responseHarness(), next);
  const blocked = responseHarness();
  limiter({ ip: "client-a" }, blocked, next);
  assert.equal(nextCalls, 2);
  assert.equal(blocked.statusCode, 429);
  assert.equal(blocked.headers["Retry-After"], "60");
  assert.equal(blocked.body.error, "RATE_LIMITED");
});

test("keeps separate client keys in separate buckets", () => {
  const limiter = createRateLimiter({ limit: 1, windowMs: 60_000 });
  let nextCalls = 0;
  const next = () => { nextCalls += 1; };
  limiter({ ip: "client-a" }, responseHarness(), next);
  limiter({ ip: "client-b" }, responseHarness(), next);
  assert.equal(nextCalls, 2);
});
