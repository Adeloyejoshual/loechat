import test from "node:test";
import assert from "node:assert/strict";
import { buildPrompt } from "./promptBuilder.js";
import { searchWeb } from "./webSearchService.js";

test("buildPrompt includes compact web context without exceeding the legacy model budget", () => {
  const result = buildPrompt([], "What is the latest update?", "A new policy was announced by the government this morning. A new policy was announced by the government this morning. A new policy was announced by the government this morning. A new policy was announced by the government this morning. A new policy was announced by the government this morning. ");
  assert.match(result.prompt, /Web:/);
  assert.match(result.prompt, /What is the latest update\?/);
  assert.ok(Buffer.byteLength(result.prompt, "utf8") <= 127);
  assert.equal(result.webContextIncluded, true);
  assert.equal(result.webContextTruncated, true);
});

test("searchWeb rejects requests when the server key is missing", async () => {
  const previousKey = process.env.BRAVE_SEARCH_API_KEY;
  const previousEnabled = process.env.LOECHAT_WEB_SEARCH_ENABLED;
  delete process.env.BRAVE_SEARCH_API_KEY;
  delete process.env.LOECHAT_WEB_SEARCH_ENABLED;
  try {
    await assert.rejects(searchWeb("latest news"), error => error.code === "WEB_SEARCH_NOT_CONFIGURED" && error.status === 503);
  } finally {
    if (previousKey === undefined) delete process.env.BRAVE_SEARCH_API_KEY;
    else process.env.BRAVE_SEARCH_API_KEY = previousKey;
    if (previousEnabled === undefined) delete process.env.LOECHAT_WEB_SEARCH_ENABLED;
    else process.env.LOECHAT_WEB_SEARCH_ENABLED = previousEnabled;
  }
});

test("searchWeb normalizes results and rejects non-http links", async () => {
  const previousKey = process.env.BRAVE_SEARCH_API_KEY;
  const previousCountry = process.env.BRAVE_SEARCH_COUNTRY;
  const previousEnabled = process.env.LOECHAT_WEB_SEARCH_ENABLED;
  const previousFetch = globalThis.fetch;
  process.env.BRAVE_SEARCH_API_KEY = "test-key";
  process.env.BRAVE_SEARCH_COUNTRY = "NG";
  process.env.LOECHAT_WEB_SEARCH_ENABLED = "true";
  let requestUrl;
  let requestOptions;
  globalThis.fetch = async (url, options) => {
    requestUrl = new URL(url);
    requestOptions = options;
    return {
      ok: true,
      json: async () => ({
        web: {
          results: [
            { title: "Example result", url: "https://www.example.com/story", description: "Current information." },
            { title: "Unsafe result", url: "javascript:alert(1)", description: "Must be discarded." }
          ]
        }
      })
    };
  };
  try {
    const result = await searchWeb("latest Nigeria news");
    assert.equal(requestUrl.searchParams.get("country"), "NG");
    assert.equal(requestOptions.headers["X-Subscription-Token"], "test-key");
    assert.equal(result.results.length, 1);
    assert.equal(result.results[0].domain, "example.com");
    assert.equal(result.provider, "Brave Search");
  } finally {
    globalThis.fetch = previousFetch;
    if (previousKey === undefined) delete process.env.BRAVE_SEARCH_API_KEY;
    else process.env.BRAVE_SEARCH_API_KEY = previousKey;
    if (previousCountry === undefined) delete process.env.BRAVE_SEARCH_COUNTRY;
    else process.env.BRAVE_SEARCH_COUNTRY = previousCountry;
    if (previousEnabled === undefined) delete process.env.LOECHAT_WEB_SEARCH_ENABLED;
    else process.env.LOECHAT_WEB_SEARCH_ENABLED = previousEnabled;
  }
});
