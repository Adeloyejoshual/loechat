import assert from "node:assert/strict";
import test from "node:test";
import { generateWithLoeLM } from "./aiService.js";

const ENV_KEYS = [
  "AI_MODEL_PROVIDER",
  "AI_MODEL_URL",
  "AI_CHAT_COMPLETIONS_URL",
  "AI_MODEL_API_KEY",
  "AI_MODEL"
];

async function withEnvironment(values, run) {
  const previous = Object.fromEntries(ENV_KEYS.map(key => [key, process.env[key]]));
  for (const key of ENV_KEYS) delete process.env[key];
  Object.assign(process.env, values);
  const previousFetch = globalThis.fetch;
  try {
    return await run();
  } finally {
    for (const key of ENV_KEYS) {
      if (previous[key] === undefined) delete process.env[key];
      else process.env[key] = previous[key];
    }
    globalThis.fetch = previousFetch;
  }
}

test("OpenAI-compatible provider receives system instruction and role-aware history", async () => {
  await withEnvironment({
    AI_MODEL_PROVIDER: "chat-completions",
    AI_CHAT_COMPLETIONS_URL: "https://provider.example/v1/chat/completions",
    AI_MODEL: "example-model",
    AI_MODEL_API_KEY: "test-key"
  }, async () => {
    let request;
    globalThis.fetch = async (url, options) => {
      request = { url, options };
      return {
        ok: true,
        status: 200,
        json: async () => ({
          model: "actual-model",
          choices: [{ message: { content: "Hello! I can help." } }],
          usage: { completion_tokens: 6 }
        })
      };
    };

    const result = await generateWithLoeLM({
      prompt: "unused by hosted provider",
      messages: [
        { role: "user", content: "Hey" },
        { role: "assistant", content: "Hi there." },
        { role: "user", content: "How are you?" }
      ]
    });

    assert.equal(result.text, "Hello! I can help.");
    assert.equal(result.model, "actual-model");
    assert.equal(result.generatedTokens, 6);
    assert.equal(request.url, "https://provider.example/v1/chat/completions");
    assert.equal(request.options.headers.Authorization, "Bearer test-key");
    const body = JSON.parse(request.options.body);
    assert.equal(body.model, "example-model");
    assert.equal(body.messages[0].role, "system");
    assert.match(body.messages[0].content, /Do not invent facts/);
    assert.deepEqual(body.messages.slice(1), [
      { role: "user", content: "Hey" },
      { role: "assistant", content: "Hi there." },
      { role: "user", content: "How are you?" }
    ]);
  });
});

test("missing hosted provider configuration fails clearly without a network request", async () => {
  await withEnvironment({ AI_MODEL_PROVIDER: "chat-completions" }, async () => {
    globalThis.fetch = async () => assert.fail("fetch must not be called");
    await assert.rejects(
      generateWithLoeLM({ prompt: "Hello", messages: [{ role: "user", content: "Hello" }] }),
      error => error.status === 503 && /AI_CHAT_COMPLETIONS_URL/.test(error.message)
    );
  });
});

test("local LoeLM provider continues to use its private generation endpoint", async () => {
  await withEnvironment({
    AI_MODEL_PROVIDER: "loelm",
    AI_MODEL_URL: "http://model.internal/",
    AI_MODEL_API_KEY: "local-key"
  }, async () => {
    let request;
    globalThis.fetch = async (url, options) => {
      request = { url, options };
      return {
        ok: true,
        status: 200,
        json: async () => ({ success: true, text: "Research response", model: "LoeLM", generated_tokens: 2 })
      };
    };
    const result = await generateWithLoeLM({ prompt: "Hello", messages: [] });
    assert.equal(request.url, "http://model.internal/generate");
    assert.equal(request.options.headers["X-LoeLM-API-Key"], "local-key");
    assert.equal(result.text, "Research response");
  });
});
