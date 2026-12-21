import test from "node:test";
import assert from "node:assert/strict";
import { getBuiltInReply, isSimpleGreeting, shouldUseWebSearch } from "./builtinReplies.js";

test("greetings are sent to LoeLM rather than answered with a fixed template", () => {
  for (const message of ["Hey", "hello!", "Hi there", "Good morning", "How are you?"]) {
    assert.equal(isSimpleGreeting(message), true, message);
    assert.equal(getBuiltInReply(message), null, message);
    assert.equal(shouldUseWebSearch(message, true), false, message);
  }
});

test("search skips greetings and built-ins but remains available for substantive prompts", () => {
  for (const message of ["A", "Thanks", "Good"]) {
    assert.equal(shouldUseWebSearch(message, true), false, message);
  }
  assert.equal(shouldUseWebSearch("Where is Lagos?", true), true);
  assert.equal(shouldUseWebSearch("Where is Lagos?", false), false);
});

test("recognizes common greeting variants without manufacturing replies", () => {
  for (const message of [
    "hello!",
    "Hi there",
    "Hey, how are you doing today?",
    "Hello! How are you doing today? I'm happy to chat with you.",
    "How are you?"
  ]) {
    assert.equal(isSimpleGreeting(message), true, message);
    assert.equal(getBuiltInReply(message), null, message);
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

test("responds to an exact positive acknowledgement without invoking LoeLM", () => {
  for (const message of ["Good", "Great!", "Nice.", "Sounds good"]) {
    const result = getBuiltInReply(message);
    assert.equal(result?.kind, "template-response", message);
    assert.equal(result?.model, "LoeChat built-in acknowledgement", message);
    assert.match(result?.text, /Glad to hear it/);
  }
});

test("routes formal greetings to LoeLM while retaining a fixed assistance clarification", () => {
  for (const message of ["Good morning.", "Good afternoon!", "Good evening"]) {
    assert.equal(isSimpleGreeting(message), true, message);
    assert.equal(getBuiltInReply(message), null, message);
  }

  const assistance = getBuiltInReply("I need assistance");
  assert.equal(assistance?.model, "LoeChat built-in assistance");
  assert.match(assistance?.text ?? "", /Please describe what you need help with/);
});

test("handles common thanks and farewell turns with built-in replies", () => {
  const cases = [
    ["Thanks!", /You're welcome/, "thanks"],
    ["Thank you", /You're welcome/, "thanks"],
    ["Bye", /Goodbye/, "farewell"],
    ["See you!", /come back/, "farewell"]
  ];
  for (const [message, expectedText, label] of cases) {
    const result = getBuiltInReply(message);
    assert.equal(result?.model, `LoeChat built-in ${label}`, message);
    assert.match(result?.text ?? "", expectedText, message);
  }
});

test("asks for clarification on a single-letter message without claiming it was model-generated", () => {
  const result = getBuiltInReply("A");
  assert.equal(result?.model, "LoeChat built-in clarification");
  assert.equal(result?.kind, "template-response");
  assert.match(result?.text ?? "", /received the letter “A”/);
  assert.match(result?.text ?? "", /choosing an option/);
  assert.equal(getBuiltInReply("AB"), null);
  assert.equal(getBuiltInReply("A is my answer"), null);
});

test("normalizes Unicode punctuation and spacing in simple messages", () => {
  const bored = getBuiltInReply("  I’m   bored.  ");
  assert.equal(bored?.model, "LoeChat built-in boredom");

  const thanks = getBuiltInReply("Ｔｈａｎｋｓ!");
  assert.equal(thanks?.model, "LoeChat built-in thanks");
});

test("offers a useful next step for boredom and returns a fixed clean joke", () => {
  const bored = getBuiltInReply("I'm bored.");
  assert.equal(bored?.model, "LoeChat built-in boredom");
  assert.match(bored?.text ?? "", /word game/);

  const joke = getBuiltInReply("Tell me a joke!");
  assert.equal(joke?.model, "LoeChat built-in joke");
  assert.match(joke?.text ?? "", /scarecrow/);
});

test("answers exact help and identity questions honestly", () => {
  const help = getBuiltInReply("What can you do?");
  assert.equal(help?.model, "LoeChat built-in capabilities");
  assert.match(help?.text ?? "", /may make mistakes or give incoherent replies/);

  const identity = getBuiltInReply("Who are you?");
  assert.equal(identity?.model, "LoeChat built-in identity");
  assert.match(identity?.text ?? "", /I'm LoeChat/);
});

test("does not use the acknowledgement for substantive or qualified replies", () => {
  for (const message of [
    "Yes, explain algebra",
    "Yes because I agree",
    "I said yep earlier",
    "Good morning, explain algebra",
    "Thanks, now explain algebra",
    "Who are you and how do you work?",
    "I need assistance with my tax filing",
    "I'm bored, suggest a cheap activity in Lagos",
    "Tell me a joke about physics and explain it"
  ]) {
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
