const NONWORD_PATTERN = /[^\p{L}\p{N}]+/u;
const REPEATED_CHAR_PATTERN = /(.)\1{3,}/gu;

/**
 * Mechanical smoke diagnostics for obvious generation problems.
 * These checks cannot determine meaning, correctness, safety, or overall quality.
 */
export function assessGeneratedText(text) {
  if (typeof text !== "string") {
    return { degenerate: true, reason: "non-text", signals: ["non-text"], tokenCount: 0, uniqueShare: 0, dominantShare: 0, adjacentRepeatShare: 0, repeatedTrigramShare: 0, possiblePrefixFragmentPairs: 0, replacementCharacterCount: 0 };
  }

  const tokens = text.toLocaleLowerCase("en").split(NONWORD_PATTERN).filter(Boolean);
  const counts = new Map();
  let adjacentRepeats = 0;
  for (let index = 0; index < tokens.length; index += 1) {
    counts.set(tokens[index], (counts.get(tokens[index]) || 0) + 1);
    if (index > 0 && tokens[index] === tokens[index - 1]) adjacentRepeats += 1;
  }

  const tokenCount = tokens.length;
  const uniqueShare = tokenCount ? counts.size / tokenCount : 0;
  const dominantShare = tokenCount ? Math.max(...counts.values()) / tokenCount : 0;
  const adjacentRepeatShare = adjacentRepeats / Math.max(1, tokenCount - 1);
  const trigrams = [];
  for (let index = 0; index + 2 < tokenCount; index += 1) {
    trigrams.push(tokens.slice(index, index + 3).join(" "));
  }
  const trigramCounts = new Map();
  for (const trigram of trigrams) trigramCounts.set(trigram, (trigramCounts.get(trigram) || 0) + 1);
  const repeatedTrigramShare = trigrams.length
    ? [...trigramCounts.values()].filter(count => count > 1).reduce((sum, count) => sum + count, 0) / trigrams.length
    : 0;
  let possiblePrefixFragmentPairs = 0;
  for (let index = 0; index + 1 < tokenCount; index += 1) {
    const left = tokens[index];
    const right = tokens[index + 1];
    if (left.length >= 3 && left.length <= 4 && right.length >= left.length + 2 && right.startsWith(left)) {
      possiblePrefixFragmentPairs += 1;
    }
  }
  const replacementCharacterCount = [...text].filter(char => char === "\uFFFD").length;
  const repeatedCharacterRuns = [...text.matchAll(REPEATED_CHAR_PATTERN)].length;
  const signals = [];

  if (!text.trim() || tokenCount === 0) signals.push("empty-or-no-words");
  if (replacementCharacterCount) signals.push("invalid-utf8-replacement-character");
  if (tokenCount >= 9 && dominantShare > 0.34) signals.push("dominant-token");
  if (tokenCount >= 14 && uniqueShare < 0.42) signals.push("low-lexical-diversity");
  if (tokenCount >= 9 && adjacentRepeatShare > 0.2) signals.push("adjacent-repetition");
  if (trigrams.length >= 6 && repeatedTrigramShare > 0.25) signals.push("repeated-three-word-phrase");
  if (possiblePrefixFragmentPairs) signals.push("possible-word-fragment");
  if (repeatedCharacterRuns) signals.push("long-repeated-character-run");

  return {
    degenerate: signals.length > 0,
    reason: signals[0] || (tokenCount < 9 ? "short-reply" : "varied"),
    signals,
    tokenCount,
    uniqueShare,
    dominantShare,
    adjacentRepeatShare,
    repeatedTrigramShare,
    possiblePrefixFragmentPairs,
    replacementCharacterCount,
    repeatedCharacterRuns
  };
}

export function isObviouslyDegenerate(text) {
  return assessGeneratedText(text).degenerate;
}
