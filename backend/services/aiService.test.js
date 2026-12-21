import test from "node:test";
import assert from "node:assert/strict";
import { generateWithLoeLM } from "./aiService.js";

const originalFetch = globalThis.fetch;
const originalUrl = process.env.AI_MODEL_URL;
const originalKey = process.env.AI_MODEL_API_KEY;

function restoreEnvironment() {
  globalThis.fetch = originalFetch;
  if (originalUrl === undefined) delete process.env.AI_MODEL_URL;
  else process.env.AI_MODEL_URL = originalUrl;
  if (originalKey === undefined) delete process.env.AI_MODEL_API_KEY;
  else process.env.AI_MODEL_API_KEY = originalKey;
}

test("passes checkpoint identity through from the loaded inference service", async () => {
  const hash = "a".repeat(64);
  process.env.AI_MODEL_URL = "http://model.test";
  process.env.AI_MODEL_API_KEY = "test-key";
  globalThis.fetch = async () => new Response(JSON.stringify({
    success: true,
    model: "LoeLM",
    experiment_label: "RESEARCH STAGING",
    checkpoint_sha256: hash,
    text: "Test output",
    generated_tokens: 3,
    diagnostics: { reliability_status: "no-obvious-mechanical-issue", signals: [] }
  }), { status: 200, headers: { "content-type": "application/json" } });

  try {
    const result = await generateWithLoeLM("A prompt that must not be returned in diagnostics");
    assert.equal(result.checkpointSha256, hash);
    assert.equal(result.experimentLabel, "RESEARCH STAGING");
    assert.equal(result.text, "Test output");
  } finally {
    restoreEnvironment();
  }
});

test("reports model service outages with a safe, specific error code", async () => {
  process.env.AI_MODEL_URL = "http://model.test";
  process.env.AI_MODEL_API_KEY = "test-key";
  globalThis.fetch = async () => new Response(JSON.stringify({ success: false }), { status: 503 });
  try {
    await assert.rejects(generateWithLoeLM("prompt"), error => {
      assert.equal(error.code, "AI_MODEL_GENERATION_FAILED");
      assert.equal(error.status, 503);
      return true;
    });
  } finally {
    restoreEnvironment();
  }
});

test("retries once only when inference explicitly reports not-ready", async () => {
  process.env.AI_MODEL_URL = "http://model.test";
  process.env.AI_MODEL_API_KEY = "test-key";
  let calls = 0;
  globalThis.fetch = async () => {
    calls += 1;
    if (calls === 1) return new Response(JSON.stringify({ detail: { code: "LOELM_NOT_READY" } }), { status: 503 });
    return new Response(JSON.stringify({ success: true, text: "A reply.", diagnostics: { signals: [] } }), { status: 200 });
  };
  try {
    const result = await generateWithLoeLM("prompt");
    assert.equal(result.text, "A reply.");
    assert.equal(calls, 2);
  } finally {
    restoreEnvironment();
  }
});

test("maps specific inference failures without surfacing arbitrary upstream details", async () => {
  process.env.AI_MODEL_URL = "http://model.test";
  process.env.AI_MODEL_API_KEY = "test-key";
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: {
    code: "LOELM_OUT_OF_MEMORY", message: "private upstream internals"
  } }), { status: 503 });
  try {
    await assert.rejects(generateWithLoeLM("prompt"), error => {
      assert.equal(error.code, "AI_MODEL_OUT_OF_MEMORY");
      assert.equal(error.upstreamStatus, 503);
      assert.equal(error.upstreamCode, "LOELM_OUT_OF_MEMORY");
      assert.doesNotMatch(error.message, /private upstream internals/);
      return true;
    });
  } finally {
    restoreEnvironment();
  }
});

test("preserves only numeric, safe empty-generation diagnostics from LoeLM", async () => {
  process.env.AI_MODEL_URL = "http://model.test";
  process.env.AI_MODEL_API_KEY = "test-key";
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: {
    code: "LOELM_EMPTY_OUTPUT", generated_tokens: 1, eos_position: null,
    latency_ms: 12.5, prompt_tokens_used: 127, prompt: "must not pass through"
  } }), { status: 502 });
  try {
    await assert.rejects(generateWithLoeLM("prompt"), error => {
      assert.equal(error.code, "AI_MODEL_EMPTY_OUTPUT");
      assert.deepEqual(error.upstreamDiagnostics, {
        generated_tokens: 1, latency_ms: 12.5, prompt_tokens_used: 127
      });
      assert.equal(JSON.stringify(error.upstreamDiagnostics).includes("must not pass through"), false);
      return true;
    });
  } finally {
    restoreEnvironment();
  }
});

test("rejects a successful upstream response with only whitespace as invalid empty output", async () => {
  process.env.AI_MODEL_URL = "http://model.test";
  process.env.AI_MODEL_API_KEY = "test-key";
  globalThis.fetch = async () => new Response(JSON.stringify({
    success: true,
    text: "   ",
    generated_tokens: 1
  }), { status: 200 });
  try {
    await assert.rejects(generateWithLoeLM("prompt"), error => {
      assert.equal(error.code, "AI_MODEL_INVALID_RESPONSE");
      assert.equal(error.status, 502);
      return true;
    });
  } finally {
    restoreEnvironment();
  }
});

test("does not treat an invalid checkpoint digest as model identity", async () => {
  process.env.AI_MODEL_URL = "http://model.test";
  process.env.AI_MODEL_API_KEY = "test-key";
  globalThis.fetch = async () => new Response(JSON.stringify({
    success: true,
    text: "Test output",
    checkpoint_sha256: "not-a-hash",
    diagnostics: { signals: [] }
  }), { status: 200, headers: { "content-type": "application/json" } });

  try {
    const result = await generateWithLoeLM("prompt");
    assert.equal(result.checkpointSha256, null);
  } finally {
    restoreEnvironment();
  }
});
