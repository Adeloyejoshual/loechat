import test from "node:test";
import assert from "node:assert/strict";
import { buildPrompt } from "./promptBuilder.js";
import { searchWeb } from "./webSearchService.js";

const saved = {};
function setEnv(key, value) {
  if (!(key in saved)) saved[key] = process.env[key];
  if (value === undefined) delete process.env[key];
  else process.env[key] = value;
}
function mockFetch(handler) {
  const original = globalThis.fetch;
  globalThis.fetch = handler;
  return () => { globalThis.fetch = original; };
}
function response(payload, status = 200) {
  return { ok: status >= 200 && status < 300, status, json: async () => payload };
}

test("Tavily retrieves safe source metadata using server-side authentication only", async () => {
  setEnv("TAVILY_API_KEY", "private-test-key");
  setEnv("LOECHAT_WEB_SEARCH_ENABLED", "true");
  let restoreFetch;
  try {
    restoreFetch = mockFetch(async (url, options) => {
      assert.equal(url, "https://api.tavily.com/search");
      assert.equal(options.method, "POST");
      assert.equal(options.headers["Content-Type"], "application/json");
      const body = JSON.parse(options.body);
      assert.equal(body.api_key, "private-test-key");
      assert.equal(body.query, "latest Nigeria news");
      assert.equal(body.include_answer, false);
      return response({ results: [
        { title: "Current story", url: "https://www.example.com/story", content: "News summary." },
        { title: "Bad scheme", url: "javascript:alert(1)", content: "discard" },
        { title: "Credentials", url: "https://user:pass@example.org", content: "discard" }
      ] });
    });
    const result = await searchWeb("latest Nigeria news");
    assert.equal(result.provider, "Tavily Search");
    assert.equal(result.results.length, 1);
    assert.deepEqual(result.results[0], {
      title: "Current story", url: "https://www.example.com/story", description: "News summary.", domain: "example.com"
    });
    assert.match(result.context, /Current story/);
  } finally {
    restoreFetch?.();
    for (const [key, value] of Object.entries(saved)) {
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
      delete saved[key];
    }
  }
});

test("empty Tavily results return an empty context and source list", async () => {
  setEnv("TAVILY_API_KEY", "private-test-key");
  const restoreFetch = mockFetch(async () => response({ results: [] }));
  try {
    assert.deepEqual(await searchWeb("no matching pages"), {
      query: "no matching pages", results: [], context: "", provider: "Tavily Search"
    });
  } finally {
    restoreFetch();
    for (const [key, value] of Object.entries(saved)) {
      if (value === undefined) delete process.env[key]; else process.env[key] = value;
      delete saved[key];
    }
  }
});

test("missing API key fails safely without disclosing key material", async () => {
  setEnv("TAVILY_API_KEY", undefined);
  setEnv("LOECHAT_WEB_SEARCH_ENABLED", undefined);
  try {
    await assert.rejects(searchWeb("latest news"), error => {
      assert.equal(error.code, "WEB_SEARCH_NOT_CONFIGURED");
      assert.equal(error.status, 503);
      assert.doesNotMatch(error.message, /TAVILY|private/i);
      return true;
    });
  } finally {
    for (const [key, value] of Object.entries(saved)) {
      if (value === undefined) delete process.env[key]; else process.env[key] = value;
      delete saved[key];
    }
  }
});

test("timeouts and provider rate limits return sanitized errors", async () => {
  setEnv("TAVILY_API_KEY", "private-test-key");
  let restoreFetch = mockFetch(async () => { throw Object.assign(new Error("timed out"), { name: "TimeoutError" }); });
  try {
    await assert.rejects(searchWeb("latest news"), error => error.code === "WEB_SEARCH_TIMEOUT" && error.status === 504);
  } finally { restoreFetch(); }
  restoreFetch = mockFetch(async () => response({}, 429));
  try {
    await assert.rejects(searchWeb("latest news"), error => error.code === "WEB_SEARCH_RATE_LIMITED" && error.status === 429);
  } finally {
    restoreFetch();
    for (const [key, value] of Object.entries(saved)) {
      if (value === undefined) delete process.env[key]; else process.env[key] = value;
      delete saved[key];
    }
  }
});

test("web context remains inside the existing 127-byte model prompt budget", () => {
  const result = buildPrompt([], "What is the latest update?", "A retrieved page contains relevant current information. ".repeat(20));
  assert.match(result.prompt, /Web:/);
  assert.match(result.prompt, /What is the latest update\?/);
  assert.ok(Buffer.byteLength(result.prompt, "utf8") <= 127);
  assert.ok(result.bytesSent <= result.limitBytes);
  assert.equal(result.hardLimitBytes, 127);
  assert.equal(result.reservedGenerationTokens, 32);
  assert.equal(result.webContextIncluded, true);
  assert.equal(result.webContextTruncated, true);
});
