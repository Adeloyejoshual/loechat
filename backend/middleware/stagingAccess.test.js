import test, { after } from "node:test";
import assert from "node:assert/strict";
import requireStagingAccess from "./stagingAccess.js";

function responseHarness() {
  return {
    statusCode: 200,
    body: null,
    status(code) { this.statusCode = code; return this; },
    json(value) { this.body = value; return this; }
  };
}

const originalKey = process.env.LOECHAT_STAGING_ACCESS_KEY;
after(() => {
  if (originalKey === undefined) delete process.env.LOECHAT_STAGING_ACCESS_KEY;
  else process.env.LOECHAT_STAGING_ACCESS_KEY = originalKey;
});

test("fails closed when private staging has no configured access key", () => {
  delete process.env.LOECHAT_STAGING_ACCESS_KEY;
  const res = responseHarness();
  let nextCalled = false;
  requireStagingAccess({ get: () => "" }, res, () => { nextCalled = true; });
  assert.equal(res.statusCode, 503);
  assert.equal(res.body.error, "STAGING_ACCESS_NOT_CONFIGURED");
  assert.equal(nextCalled, false);
});

test("requires the matching staging key", () => {
  process.env.LOECHAT_STAGING_ACCESS_KEY = "s".repeat(40);
  const denied = responseHarness();
  requireStagingAccess({ get: () => "wrong" }, denied, () => {});
  assert.equal(denied.statusCode, 401);
  const allowed = responseHarness();
  let nextCalled = false;
  requireStagingAccess({ get: () => "s".repeat(40) }, allowed, () => { nextCalled = true; });
  assert.equal(nextCalled, true);
});
