import test from "node:test";
import assert from "node:assert/strict";
import { getBuiltInReply } from "./builtinReplies.js";

test("returns an explicit template reply for a plain greeting", () => {
  const result = getBuiltInReply("Hey");
  assert.equal(result.kind, "template-response");
  assert.match(result.text, /ready to chat/);
  assert.equal(result.model, "LoeChat built-in greeting");
});

test("recognizes common greeting variants", () => {
  for (const message of [
    "hello!",
    "Hi there",
    "Hey, how are you doing today?",
    "Hello! How are you doing today? I'm happy to chat with you.",
    "How are you?"
  ]) {
    assert.equal(getBuiltInReply(message)?.kind, "template-response", message);
  }
});

test("gives a brief built-in acknowledgement for an exact affirmative", () => {
  for (const message of ["Yes", "yeah!", "Yep.", "Sure", "OK", "Absolutely!"]) {
    const result = getBuiltInReply(message);
    assert.equal(result?.kind, "template-response", message);
    assert.equal(result?.model, "LoeChat built-in acknowledgement", message);
    assert.match(result?.text, /What would you like to talk about/);
  }
});

test("does not use the acknowledgement for substantive or qualified replies", () => {
  for (const message of ["Yes, explain algebra", "Yes because I agree", "I said yep earlier"]) {
    assert.equal(getBuiltInReply(message), null, message);
  }
});

test("does not answer substantive prompts with the greeting template", () => {
  for (const message of [
    "Explain how artificial intelligence works.",
    "2+2",
    "I said hey, now tell me about algebra."
  ]) {
    assert.equal(getBuiltInReply(message), null, message);
  }
});
