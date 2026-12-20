import test from "node:test";
import assert from "node:assert/strict";
import { isObviouslyDegenerate } from "./outputQuality.js";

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
});

test("treats non-text output as degenerate", () => {
  assert.equal(isObviouslyDegenerate(null), true);
  assert.equal(isObviouslyDegenerate("   "), true);
});
