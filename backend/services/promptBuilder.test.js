import test from "node:test";
import assert from "node:assert/strict";
import { buildPrompt } from "./promptBuilder.js";

test("prioritizes the current turn and reports omitted history without leaking text", () => {
  const history = Array.from({ length: 8 }, (_, index) => ({
    role: index % 2 ? "assistant" : "user",
    content: `${index}:` + "a".repeat(40)
  }));
  history.push({ role: "system", content: "must not be included" });
  const result = buildPrompt(history, "A");
  assert.ok(result.bytesSent <= result.limitBytes);
  assert.ok(result.limitBytes <= result.hardLimitBytes);
  assert.equal(result.reservedGenerationTokens, 32);
  assert.equal(result.limitBytes, 95);
  assert.equal(result.prompt.endsWith("User: A\nAssistant:"), true);
  assert.equal(result.prompt.includes("system"), false);
  assert.equal(result.historyTurnsIncluded < result.historyTurnsAvailable, true);
  assert.equal(result.historyTurnsOmitted, result.historyTurnsAvailable - result.historyTurnsIncluded);
  assert.equal(result.truncated, true);
  assert.equal("content" in result, false);
});

test("caps an oversized current message at a valid UTF-8 boundary and flags it", () => {
  const result = buildPrompt([], "😀".repeat(100));
  assert.ok(result.bytesSent <= 127);
  assert.equal(result.currentMessageTruncated, true);
  assert.equal(result.prompt.startsWith("User: "), true);
  assert.equal(result.prompt.endsWith("\nAssistant:"), true);
  assert.equal(result.prompt.includes("\ufffd"), false);
});

test("does not report clipping when current turn and requested history fit", () => {
  const result = buildPrompt([{ role: "user", content: "Earlier question?" }], "A");
  assert.equal(result.truncated, false);
  assert.equal(result.currentMessageTruncated, false);
  assert.equal(result.historyTurnsIncluded, 1);
  assert.ok(result.bytesSent <= 127);
});
