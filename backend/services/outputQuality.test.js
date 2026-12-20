import test from "node:test";
import assert from "node:assert/strict";
import { assessGeneratedText, isObviouslyDegenerate } from "./outputQuality.js";

test("flags the observed repetitive LoeLM-style babble", () => {
  const response = "the whe so he the the the we sere the as and and and of the the wer the the the the the sof the and the the suserers an";
  assert.equal(isObviouslyDegenerate(response), true);
});

test("flags an output dominated by repeated function words", () => {
  assert.equal(isObviouslyDegenerate("and the the the the the our the and the the mat the the"), true);
});

test("does not flag concise or varied coherent replies", () => {
  assert.equal(isObviouslyDegenerate("Hello! How can I help?"), false);
  assert.equal(
    isObviouslyDegenerate("Artificial intelligence is software that learns patterns from examples and uses them to make predictions or generate content."),
    false
  );
  assert.equal(
    isObviouslyDegenerate("Hello! How are you doing today? I'm happy to chat with you."),
    false
  );
});

test("returns privacy-safe metrics explaining why generated text was suppressed", () => {
  const result = assessGeneratedText("the the the the the the the the the the the");
  assert.equal(result.degenerate, true);
  assert.equal(result.reason, "dominant-token");
  assert.equal(result.tokenCount, 11);
  assert.equal(result.dominantShare, 1);
  assert.equal("text" in result, false);
});

test("flags a short generated reply with a likely clipped-word fragment", () => {
  const result = assessGeneratedText("Where as asks about a ute pla place.");
  assert.equal(result.degenerate, true);
  assert.equal(result.reason, "possible-word-fragment");
  assert.equal(result.possiblePrefixFragmentPairs, 1);
});

test("treats non-text output as degenerate", () => {
  assert.equal(isObviouslyDegenerate(null), true);
  assert.equal(isObviouslyDegenerate("   "), true);
});
