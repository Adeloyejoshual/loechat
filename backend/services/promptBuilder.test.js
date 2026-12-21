import test from "node:test";
import assert from "node:assert/strict";
import { buildPrompt } from "./promptBuilder.js";

test("reports whether application prompt clipping occurred without exposing prompt text as metadata", () => {
  const result = buildPrompt([], "x".repeat(4000));
  assert.equal(result.charactersSent, 3000);
  assert.equal(result.truncated, true);
  assert.equal(result.charactersBeforeLimit, 4017);
  assert.equal(result.prompt.startsWith("x"), true);
  assert.equal("content" in result, false);
});

test("keeps only the six newest allowed history turns and caps each turn", () => {
  const history = Array.from({ length: 8 }, (_, index) => ({
    role: index % 2 ? "assistant" : "user",
    content: `${index}:` + "a".repeat(800)
  }));
  history.push({ role: "system", content: "must not be included" });
  const result = buildPrompt(history, "current");
  assert.equal(result.truncated, true);
  assert.equal(result.prompt.includes("0:"), false);
  assert.equal(result.prompt.includes("1:"), false);
  assert.equal(result.prompt.includes("system"), false);
  assert.equal(result.prompt.endsWith("User: current\nAssistant:"), true);
});
